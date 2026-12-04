#!/usr/bin/env python3
"""Genera diag_truth.h para el parche diag-stage4-sumas.patch: sumas de 32 bits por bloque de 64 KB del juego original
(sin la capa de botones), calculadas en el PC. El stub de diagnóstico las compara con lo que quedó en RAM tras el handoff.
Uso: python3 -I gen_diag_truth.py <carpeta GDI con la capa> <salida.h> [layout_P1 layout_P2 [máscara_cheats]]
Sin layouts: la verdad es el juego original (para LOADER_MENU=0). Con layouts: el juego original con la capa de esos
layouts y cheats ya aplicada (para el menú con START sin cambiar nada: JAPAN JAPAN 0), calculada con layer.py."""
import importlib.util, struct, sys
from pathlib import Path

here = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("layer", here.parent / "button-layer" / "layer.py")
L = importlib.util.module_from_spec(spec); spec.loader.exec_module(L)
PAYLOAD, BLOCK_WORDS = 1189920, 16384

g = bytearray((Path(sys.argv[1]) / "track04.iso").read_bytes())
o = lambda a: a - L.LOAD_BASE
L.unpatch(g)
if len(sys.argv) > 3:
    names = sys.argv[3:5]
    mask = int(sys.argv[5], 0) if len(sys.argv) > 5 else 0
    for a, d in L.build_patches({i: L.LAYOUTS[n] for i, n in enumerate(names)}, mask).items():
        g[o(a):o(a) + len(d)] = d
w = struct.unpack("<%dI" % (PAYLOAD // 4), bytes(g[:PAYLOAD]))
sums = [sum(w[b * BLOCK_WORDS:(b + 1) * BLOCK_WORDS]) & 0xffffffff for b in range((len(w) + BLOCK_WORDS - 1) // BLOCK_WORDS)]
Path(sys.argv[2]).write_text("/* generado por gen_diag_truth.py */\nstatic const unsigned int diag_truth[%d] = {%s};\n" % (len(sums), ",".join("0x%08xu" % x for x in sums)))
