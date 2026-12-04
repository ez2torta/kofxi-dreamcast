#!/usr/bin/env python3
"""Comprueba de punta a punta un GDI con música alternativa (build_all.py --music-pack), sin emulador.

  source tools/kos/environ.sh && python3 -I dreamcast/gdi-from-rom/verify_music_gdi.py --gdi build/gdi-kofxi-music --pack build/music-pack

Para cada pista del paquete y cada selección (0 arcade, 1 arrange): lee el record del filesystem del track03 tal como lo hace el
juego (desplazamiento F -> banco F // 0x6000000 -> dirección AW = F + banco * 0x02000000 -> r6 = AW - 0x11000 con flag 3), corre el driver
propio en el banco SH-4 con esa llamada y comprueba que el sector pedido contiene la versión esperada del archivo (en cuatro posiciones).
También comprueba que los archivos que no son del paquete se leen igual en las dos selecciones.
"""
import argparse, json, os, struct, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import audio_swap as sw
import gdrom_bench as B
import own_driver as O

LOADER_SECTORS = 256
GAME_SECTORS = 582
T03_LBA = 45000
T03_HEAD = 0x96000
DEST = 0x8C200000


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gdi", required=True); ap.add_argument("--pack", required=True)
    ap.add_argument("--fmem1", default=str(HERE.parents[1] / "build" / "gdi-from-rom" / "cache" / "ax3201p01.fmem1.dec"))
    a = ap.parse_args()
    gdi, pack = Path(a.gdi), Path(a.pack)
    man = json.loads((pack / "manifest.json").read_text())
    t3 = open(gdi / "track03.iso", "rb")
    t4 = (gdi / "track04.iso").read_bytes()
    game = bytearray(t4[LOADER_SECTORS * 2048:(LOADER_SECTORS + GAME_SECTORS) * 2048])

    def disc(fad, n=1):                       # FAD -> bytes del track03 (los sectores que usa la música están todos ahí)
        t3.seek((fad - 150 - T03_LBA) * 2048)
        return t3.read(n * 2048)

    def record(i):                            # record del filesystem (tabla principal, banco 0), como lo lee el juego
        r = disc(0xB18A + ((i * 64) >> 11), 2)
        o = (i * 64) & 0x7FF
        return struct.unpack_from("<II", r, o + 8), r[o + 16:o + 32].split(b"\0")[0].decode()

    blk = O.INTRO_BLK - O.BASE
    magic, sel, lo, hi, d1, d2 = struct.unpack_from("<6I", game, blk)
    assert magic == 0x52544E49 and sel == 0, "el juego del GDI no trae el bloque del toggle vacío"
    assert (lo, hi, d1, d2) == (man["lo_fad"], man["hi_fad"], man["delta1"], man["delta2"]), "la tabla del driver no coincide con el paquete"

    def read_fad(sel, r6, flag=3, ln=0x800):
        img = bytearray(game)
        struct.pack_into("<I", img, blk + 4, sel)
        m = B.make_machine(Path(a.fmem1), B.FakeBios(), program=bytes(img))
        rc = m.call(B.READ, (DEST, flag, r6, ln))
        assert rc == 0, "read devolvió %d" % rc
        send = [e for e in m.bios.log if e[0] == "send"][0]
        return send[2][0]

    def game_r6(F):                           # lo que el juego le pasa al driver para el desplazamiento plano F
        bank = F // 0x6000000
        return F + bank * 0x02000000 - 0x11000

    ok = 0
    for t in man["tracks"]:
        (F, S), name = record(t["index"])
        assert name == t["name"] and (F, S) == (t["F"], t["S"]), "record %s: %s %#x/%d" % (t["name"], name, F, S)
        orig, arr = ((pack / ("%s.%s" % (t["id"], v))).read_bytes() for v in man["variants"])
        fa, fr = sw.adx_info(orig), sw.adx_info(arr)
        assert (fr["sr"], fr["ch"]) == (fa["sr"], fa["ch"]), "%s: arrange %d Hz %dch, arcade %d Hz %dch" % (t["id"], fr["sr"], fr["ch"], fa["sr"], fa["ch"])
        assert bool(sw.adx_loop(arr)) == bool(sw.adx_loop(orig)), "%s: loop distinto entre arcade y arrange" % t["id"]
        for sel_, tag in enumerate(man["variants"]):
            want = (pack / ("%s.%s" % (t["id"], tag))).read_bytes().ljust(S, b"\0")
            for rel in (0, 0x800, (S // 2) & ~0x7FF, S - 0x800):
                fad = read_fad(sel_, game_r6(F + rel))
                assert disc(fad) == want[rel:rel + 0x800], "%s sel %d +%#x: FAD %d no tiene %s" % (t["id"], sel_, rel, fad, tag)
                ok += 1
    # archivos fuera del paquete: iguales en las dos selecciones
    for i in (3, 4, 50, 200, 500, 900):
        (F, S), name = record(i)
        if not S or any(F == t["F"] for t in man["tracks"]):
            continue
        bank = F // 0x6000000
        r6 = game_r6(F)
        fads = {read_fad(s, r6) for s in range(len(man["variants"]))}
        assert len(fads) == 1, "%s cambia con la selección" % name
        ok += 1
    print("OK: %d lecturas verificadas (%d pistas x %d selecciones x 4 posiciones + archivos ajenos); formato y loop del arrange = arcade" % (
        ok, len(man["tracks"]), len(man["variants"])))


if __name__ == "__main__":
    main()
