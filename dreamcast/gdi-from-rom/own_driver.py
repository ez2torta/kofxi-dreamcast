#!/usr/bin/env python3
"""Variante EXPERIMENTAL de la conversión AW->DC con el driver de GD-ROM propio (gdrom_driver.S) en lugar de las 3 zonas de megavolt.

El camino «antiguo» (dc_conversion.json completo, SHA-256 de referencia) NO se toca: sigue siendo el predeterminado. Esta variante:
  * parte del programa de Atomiswave y aplica todas las zonas de megavolt EXCEPTO las del driver (zonas 5, 7 y 8: 0x8C03E412, 0x8C03F12A, 0x8C03F21A);
  * escribe en su lugar los bytes de gdrom_driver.S (init, reset, wrap, poll, read y los dos enganches), con relleno de ceros donde megavolt
    también dejaba ceros (0x8C03E554..0x8C03E677 incluye la zona de la capa de cheats, que debe quedar a cero).
Necesita las herramientas sh-elf (entorno KOS: source tools/kos/environ.sh).

  python3 -I own_driver.py --fmem1-dec build/gdi-from-rom/cache/ax3201p01.fmem1.dec --out track04.iso
"""
import argparse, importlib.util, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = 0x8C010000
SRC = HERE / "gdrom_driver.S"
MEGAVOLT_DRIVER_ZONES = {"0x8C03E412", "0x8C03F12A", "0x8C03F21A"}    # zonas que este driver sustituye
# rangos que se escriben (inicio, fin exclusivo); todo lo que el ensamblador no emite queda a cero en ellos
INTRO_BLK = 0x8C03F1B0       # bloque del toggle de música {magic, sel, lo_fad, hi_fad, delta1, delta2}
OWN_RANGES = [(0x8C03E410, 0x8C03E678), (0x8C03F12A, 0x8C03F1AC), (0x8C03F1B0, 0x8C03F1C8), (0x8C03F218, 0x8C03F37C)]


def _conv():
    sp = importlib.util.spec_from_file_location("dc_conversion", HERE / "dc_conversion.py")
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def tools():
    need = ("sh-elf-as", "sh-elf-ld", "sh-elf-objcopy", "sh-elf-nm")
    miss = [t for t in need if not shutil.which(t)]
    if miss:
        raise SystemExit("faltan %s (source tools/kos/environ.sh)" % ", ".join(miss))


def assemble():
    """Ensambla y enlaza gdrom_driver.S en 0x8C010000. Devuelve (imagen plana desde BASE, {símbolo: dirección})."""
    tools()
    with tempfile.TemporaryDirectory() as d:
        o, e, b = Path(d) / "d.o", Path(d) / "d.elf", Path(d) / "d.bin"
        subprocess.check_call(["sh-elf-as", "-little", "-isa=sh4", "-o", str(o), str(SRC)])
        subprocess.check_call(["sh-elf-ld", "-EL", "-Ttext=0x%X" % BASE, "-e", "0", "-o", str(e), str(o)], stderr=subprocess.DEVNULL)
        subprocess.check_call(["sh-elf-objcopy", "-O", "binary", "-j", ".text", str(e), str(b)])
        syms = {}
        for ln in subprocess.check_output(["sh-elf-nm", str(e)], text=True).splitlines():
            p = ln.split()
            if len(p) == 3 and not p[2].startswith(".L"):
                syms[p[2]] = int(p[0], 16)
        return b.read_bytes(), syms


def set_intro_table(img, lo, hi, delta1, delta2):
    """Escribe en el bloque del toggle de música de una imagen con el driver propio: lo/hi = rango de FAD (sectores) de la música alternativa,
    delta1/delta2 = sectores a sumar para llegar a la copia PS2 / PS2 arrange. sel queda en 0."""
    import struct
    o = INTRO_BLK - BASE
    if struct.unpack_from("<I", img, o)[0] != 0x52544E49 or any(img[o + 4:o + 24]):
        raise ValueError("la imagen no tiene el bloque del toggle vacío (¿no es el driver propio?)")
    struct.pack_into("<IIII", img, o + 8, lo, hi, delta1, delta2)


def build_track04_own(fmem_dec):
    """track04 de Dreamcast con el driver propio (bytes). No usa el SHA-256 de referencia: el resultado es otro programa."""
    conv = _conv()
    t = conv.load_table()
    if conv.sha(fmem_dec) != t["fmem1_dec_sha256"]:
        raise ValueError("fmem1 descifrado distinto del esperado (SHA-256): otra revisión de la ROM")
    img = bytearray(fmem_dec[t["fmem_skip"]:t["fmem_skip"] + t["payload"]])
    zones = [z for z in t["zones"] if z["addr"] not in MEGAVOLT_DRIVER_ZONES]
    if len(zones) != len(t["zones"]) - len(MEGAVOLT_DRIVER_ZONES):
        raise ValueError("no están las tres zonas del driver de megavolt en dc_conversion.json")
    for z in zones:
        o = int(z["addr"], 16) - BASE
        if bytes(img[o:o + len(z["aw"]) // 2]) != bytes.fromhex(z["aw"]):
            raise ValueError("zona %s: bytes AW inesperados" % z["addr"])
        img[o:o + len(z["dc"]) // 2] = bytes.fromhex(z["dc"])
    flat, _ = assemble()
    for lo, hi in OWN_RANGES:
        img[lo - BASE:hi - BASE] = flat[lo - BASE:hi - BASE].ljust(hi - lo, b"\0")
    img += bytes(t["track04_len"] - len(img))
    return bytes(img)


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--fmem1-dec", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    img = build_track04_own(Path(a.fmem1_dec).read_bytes())
    Path(a.out).write_bytes(img)
    print("track04 (driver propio, EXPERIMENTAL) escrito: %s (%d B, SHA-256 %s)" % (a.out, len(img), _conv().sha(img)[:16]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
