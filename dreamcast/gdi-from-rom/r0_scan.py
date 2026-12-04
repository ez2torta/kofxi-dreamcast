#!/usr/bin/env python3
"""R0 del plan del driver de GD-ROM propio: referencias entrantes al módulo de ROM/DMA de Atomiswave (0x8C03E400..0x8C040000).

Lee el programa de Atomiswave (ax3201p01.fmem1.dec, +0x100) y lista: literales y bra/bsr que apuntan al módulo desde fuera, bsr internos a
las entradas del DMA y los usos de los registros del DMA (0xA05F7404..7418) y de las banderas 0x8C148150/54.
  python3 -I r0_scan.py [--fmem1-dec build/gdi-from-rom/cache/ax3201p01.fmem1.dec]
"""
import argparse, struct
from pathlib import Path

B, LO, HI, PAYLOAD = 0x8C010000, 0x8C03E400, 0x8C040000, 1189920
ENTRADAS = {0x8C03E410: "init", 0x8C03F12A: "dma_start", 0x8C03F218: "read(DC)", 0x8C03F364: "cancel", 0x8C03F374: "poll"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fmem1-dec", default=str(Path(__file__).resolve().parents[2] / "build" / "gdi-from-rom" / "cache" / "ax3201p01.fmem1.dec"))
    aw = Path(ap.parse_args().fmem1_dec).read_bytes()[0x100:0x100 + PAYLOAD]
    u32 = lambda a: struct.unpack_from("<I", aw, a - B)[0]
    print("== literales que apuntan al módulo desde fuera ==")
    for a in range(B, B + len(aw) - 3, 4):
        v = u32(a)
        if LO <= v < HI and not LO <= a < HI:
            print("  0x%08X -> 0x%08X" % (a, v))
    print("== bra/bsr externos al módulo ==")
    internos = {}
    for a in range(B, B + len(aw) - 1, 2):
        w = struct.unpack_from("<H", aw, a - B)[0]
        if w >> 12 in (0xA, 0xB):
            d = w & 0xFFF
            d -= 0x1000 if d & 0x800 else 0
            t = a + 4 + 2 * d
            if LO <= t < HI:
                if LO <= a < HI:
                    if t in ENTRADAS:
                        internos.setdefault(ENTRADAS[t], []).append(a)
                else:
                    print("  %s 0x%08X -> 0x%08X" % ("bsr" if w >> 12 == 0xB else "bra", a, t))
    print("== bsr internos a las entradas del DMA ==")
    for n, l in internos.items():
        print("  %s: %s" % (n, " ".join("0x%08X" % x for x in l)))
    print("== usos de registros y banderas ==")
    for v, n in ((0xA05F7404, "GDSTAR"), (0xA05F7408, "GDLEN"), (0xA05F740C, "GDDIR"), (0xA05F7414, "GDEN"), (0xA05F7418, "GDST"), (0x8C148150, "bandera150"), (0x8C148154, "bandera154")):
        print("  %s 0x%08X: %s" % (n, v, " ".join("0x%08X" % a for a in range(B, B + len(aw) - 3, 4) if u32(a) == v)))


if __name__ == "__main__":
    main()
