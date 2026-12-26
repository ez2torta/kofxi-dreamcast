#!/usr/bin/env python3
"""EXPERIMENTAL: genera las plantillas del disco sin leer ningún GDI (IP.BIN con makeip de KOS, ISO9660 mínimo, audio en cero
y NVRAM de nvram.py: desbloqueado, free play e idioma).

  python3 -I gen_templates.py --roms roms --out build/gdi-from-rom/templates-generated [--game ngbc] [--lang en|es|ja] [--no-freeplay]

El disco se arma, pero el arranque NO está probado en emulador ni en consola.
"""
import argparse, hashlib, importlib.util, json, lzma, os, struct, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SEC = 2048
sys.path.insert(0, str(HERE.parent / "games"))
from registry import GAMES     # noqa: E402  (volumen, IP.BIN y fecha fija de cada juego: el mismo disco en cada corrida)
GDI = "4\n1 0 4 2048 track01.iso 0\n2 450 0 2352 track02.raw 0\n3 45000 4 2048 track03.iso 0\n4 450000 4 2048 track04.iso 0\n"
def both16(v): return struct.pack("<H", v) + struct.pack(">H", v)
def both32(v): return struct.pack("<I", v) + struct.pack(">I", v)
def record(name, lba, length, is_dir):
    n = 33 + len(name); n += n & 1
    r = bytearray(n)
    r[0] = n; r[2:10] = both32(lba); r[10:18] = both32(length); r[25] = 2 if is_dir else 0
    r[28:32] = both16(1); r[32] = len(name); r[33:33 + len(name)] = name
    return bytes(r)
def iso(base_lba, sectors, files, vol):
    img = bytearray(sectors * SEC); root = base_lba + 20
    p = bytearray(SEC); p[:7] = b"\x01CD001\x01"
    p[8:40] = b"SEGA SEGAKATANA".ljust(32); p[40:72] = vol.encode().ljust(32)
    p[80:88] = both32(sectors); p[120:124] = both16(1); p[124:128] = both16(1); p[128:132] = both16(SEC)
    p[132:140] = both32(10); p[140:144] = struct.pack("<I", base_lba + 18); p[148:152] = struct.pack(">I", base_lba + 19)
    p[156:190] = record(b"\0", root, SEC, True); p[190:813] = b" " * 623; p[881] = 1
    img[16 * SEC:17 * SEC] = p
    img[17 * SEC:17 * SEC + 7] = b"\xffCD001\x01"
    img[18 * SEC:18 * SEC + 10] = struct.pack("<BBIHBB", 1, 0, root, 1, 0, 0)
    img[19 * SEC:19 * SEC + 10] = struct.pack(">BBIHBB", 1, 0, root, 1, 0, 0)
    d = record(b"\0", root, SEC, True) + record(b"\1", root, SEC, True) + b"".join(record(n, l, s, False) for n, l, s in files)
    img[20 * SEC:20 * SEC + len(d)] = d
    return img


def make_ip(makeip, game):
    with tempfile.TemporaryDirectory() as t:
        ip = Path(t) / "IP.BIN"
        subprocess.run([makeip, "-f", "-g", game.ip_title, "-c", "HOMEBREW", "-i", "GD-ROM1/1", "-p", "0619810", "-d", game.ip_date, str(ip)],
                       check=True, stdout=subprocess.DEVNULL)
        data = ip.read_bytes()
    if len(data) != 16 * SEC:
        raise SystemExit("makeip dio %d B, se esperaban %d" % (len(data), 16 * SEC))
    return data


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--roms", required=True)
    ap.add_argument("--out", required=True)
    kos = os.environ.get("KOS_BASE") or str(ROOT / "tools" / "kos")
    ap.add_argument("--makeip", default=str(Path(kos) / "utils" / "makeip" / "makeip"))
    ap.add_argument("--cache", default=str(ROOT / "build" / "gdi-from-rom" / "cache"))
    ap.add_argument("--lang", default="en", choices=["en", "es", "ja"], help="idioma del juego (NVRAM inicial)")
    ap.add_argument("--no-freeplay", action="store_true", help="NVRAM sin free play (pide monedas)")
    ap.add_argument("--game", default="kofxi", choices=sorted(GAMES))
    a = ap.parse_args()
    game = GAMES[a.game]; VOL = game.base_volume
    if not Path(a.makeip).exists():
        sys.exit("falta makeip en %s: compílalo con make -C <KOS>/utils/makeip" % a.makeip)
    out = Path(a.out)
    if out.resolve() == HERE:
        sys.exit("--out no puede ser la carpeta del script: ahí va el manifiesto de referencia")
    ip = make_ip(a.makeip, game)
    sp = importlib.util.spec_from_file_location("nvram", HERE / "nvram.py"); nvram = importlib.util.module_from_spec(sp); sp.loader.exec_module(nvram)
    head = iso(45000, 300, [(b"1ST_READ.BIN;1", 450000, game.first_read_len)], VOL); head[:len(ip)] = ip
    items = {"track01.iso": bytes(iso(0, 300, [], VOL)), "track02.raw": bytes(526 * 2352), "track03_head.bin": bytes(head), "track03_tail.bin": nvram.build(a.lang, not a.no_freeplay, a.game)}
    spec = importlib.util.spec_from_file_location("roms", HERE / "roms.py"); roms = importlib.util.module_from_spec(spec); spec.loader.exec_module(roms)
    dec = roms.decrypt_game(a.game, a.roms, a.cache, lambda *_: None)
    h = hashlib.sha256(items["track03_head.bin"])
    for m in dec["mroms"]:
        h.update(m)
    h.update(items["track03_tail.bin"])
    man = {"what": "plantillas generadas, sin GDI (experimental)", "donor_volume": VOL, "head_len": 300 * SEC, "files": {},
           "track03_donor_sha256": h.hexdigest(), "track03_len": 300 * SEC + sum(len(m) for m in dec["mroms"]) + 8 * SEC, "gdi": GDI}
    (out / "templates").mkdir(parents=True, exist_ok=True)
    for n, b in items.items():
        (out / "templates" / (n + ".xz")).write_bytes(lzma.compress(b))
        man["files"][n] = {"len": len(b), "sha256": hashlib.sha256(b).hexdigest()}
    (out / "templates.json").write_text(json.dumps(man, indent=1) + "\n")
    print("plantillas generadas en", out)


if __name__ == "__main__":
    main()
