#!/usr/bin/env python3
"""Genera layer_data.h para el loader a partir de dreamcast/button-layer/layer.py.

Una sola fuente de verdad para el stub, las tablas y las comprobaciones. No lee el GDI.
"""
import importlib.util, sys
from pathlib import Path

here = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("layer", here.parent / "button-layer" / "layer.py")
layer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(layer)

NAMES = layer.MENU   # de layouts.json; el primero es el defecto del menú


def arr(name, data):
    body = ",".join("0x%02x" % b for b in data)
    return "static const unsigned char %s[%d] = {%s};\n" % (name, len(data), body)


def main(out):
    stub, tab_addr = layer.build_stub()
    hook = layer.hook_patch()
    h = ["/* generado por gen_layer_header.py: no editar */\n#pragma once\n"]
    h.append("#define LAYER_LOAD_BASE 0x%08xu\n" % layer.LOAD_BASE)
    h.append("#define LAYER_PAYLOAD_LEN %du\n" % layer.PAYLOAD_LEN)
    h.append("#define LAYER_TABLE_SIZE %du\n" % layer.TABLE_SIZE)
    h.append("#define LAYER_N_PORTS %du\n" % layer.N_PORTS)
    h.append("#define LAYER_STUB_ADDR 0x%08xu\n#define LAYER_STUB_END 0x%08xu\n" % (layer.STUB_ADDR, layer.STUB_END))
    h.append("#define LAYER_TABLES_ADDR 0x%08xu\n" % tab_addr)
    # gatillos: literales del juego que se neutralizan (dirección, bytes originales esperados)
    h.append("#define LAYER_N_TRIG %d\n" % len(layer.TRIG_LITERALS))
    h.append("static const unsigned layer_trig_addr[LAYER_N_TRIG] = {%s};\n" % ",".join("0x%08xu" % a for a in layer.TRIG_LITERALS))
    h.append(arr("layer_trig_orig", b"".join(layer.TRIG_LITERALS.values())))
    h.append("#define LAYER_HOOK_ADDR 0x%08xu\n#define LAYER_HOOK_POOL 0x%08xu\n" % (layer.HOOK_ADDR, layer.HOOK_POOL))
    h.append(arr("layer_hook_orig", layer.HOOK_ORIG))
    ((a1, d1), (a2, d2)) = sorted(hook.items())
    h.append("#define LAYER_HOOK_PATCH_ADDR 0x%08xu\n" % a1)
    h.append(arr("layer_hook_patch", d1))
    h.append(arr("layer_pool_patch", d2))
    h.append(arr("layer_stub", stub))
    h.append("#define LAYER_N_LAYOUTS %d\n" % len(NAMES))
    h.append("static const char *const layer_names[LAYER_N_LAYOUTS] = {%s};\n" % ",".join('"%s"' % n.upper().replace("_", " ") for n in NAMES))
    rows = []
    for n in NAMES:
        t = bytes(layer.TABLE_SIZE) if n == "port" else layer.table_for(layer.LAYOUTS[n])
        rows.append("{" + ",".join("0x%02x" % b for b in t) + "}")
    h.append("static const unsigned char layer_tables[LAYER_N_LAYOUTS][LAYER_TABLE_SIZE] = {%s};\n" % ",".join(rows))
    # --- datos para el editor: botones de cara, funciones y presets como arreglos ---
    btn = ["A", "B", "X", "Y", "C", "Z"]
    funcs = ["LP", "HP", "LK", "HK", "E", "NONE"]
    h.append("#define LAYER_N_BTN %d\n#define LAYER_FN_DEFAULT %d\n#define LAYER_N_FN %d\n" % (len(btn), len(funcs), len(funcs) + 1))
    h.append("static const char *const layer_btn_names[LAYER_N_BTN] = {%s};\n" % ",".join('"%s"' % b for b in btn))
    h.append("static const char *const layer_fn_names[LAYER_N_FN] = {%s,\"--\"};\n" % ",".join('"%s"' % f for f in funcs))
    h.append("static const unsigned short layer_btn_src[LAYER_N_BTN] = {%s};\n" % ",".join("0x%04x" % layer.SRC[b] for b in btn))
    h.append("static const unsigned short layer_fn_out[LAYER_N_FN] = {%s,0};\n" % ",".join("0x%04x" % layer.FUNC_OUT[f] for f in funcs))
    prows = []
    for n in NAMES:
        lay = {} if n == "port" else layer.LAYOUTS[n]
        prows.append("{" + ",".join(str(funcs.index(lay[b])) if b in lay else str(len(funcs)) for b in btn) + "}")
    h.append("static const unsigned char layer_preset_fn[LAYER_N_LAYOUTS][LAYER_N_BTN] = {%s};\n" % ",".join(prows))
    # --- cheats por frame ---
    DESC = {"TIME STOP": "ROUND CLOCK FROZEN", "SAME CHARS": "REPEAT FIGHTER IN TEAM", "ALL BOSSES": "UNLOCK BOSSES",
            "LEADER CMD": "LEADER MOVES, ANY CHAR", "P1 INF LIFE": "P1 LIFE ALWAYS FULL", "P2 INF LIFE": "P2 LIFE ALWAYS FULL",
            "P1 INF SUPER": "P1 SUPER METER FULL", "P2 INF SUPER": "P2 SUPER METER FULL",
            "P1 INF TAG": "P1 TAG METER FULL", "P2 INF TAG": "P2 TAG METER FULL"}
    stub_c, _ = layer.build_stub(cheats=True)
    h.append("#define LAYER_N_CHEATS %d\n#define LAYER_CHEAT_ADDR 0x%08xu\n#define LAYER_CHEAT_END 0x%08xu\n#define LAYER_CHEAT_RECORDS_ADDR 0x%08xu\n"
             % (len(layer.CHEATS), layer.CHEAT_ADDR, layer.CHEAT_END, layer.CHEAT_RECORDS_ADDR))
    h.append("#define LAYER_CHEAT_MAX_RECORDS %d\n" % layer.CHEAT_MAX_RECORDS)
    h.append(arr("layer_stub_cheat", stub_c))
    h.append(arr("layer_cheat_code", layer.build_cheat_routine([])))
    h.append("static const char *const layer_cheat_names[LAYER_N_CHEATS] = {%s};\n" % ",".join('"%s"' % n for n, _ in layer.CHEATS))
    h.append("static const char *const layer_cheat_desc[LAYER_N_CHEATS] = {%s};\n" % ",".join('"%s"' % DESC[n] for n, _ in layer.CHEATS))
    flat = [(i, a | k, v) for i, (_, recs) in enumerate(layer.CHEATS) for a, v, k in recs]
    h.append("#define LAYER_N_CHEAT_RECS %d\n" % len(flat))
    h.append("/* {cheat, dirección|tipo (bit 0 = 16 bits), valor} */\n")
    h.append("static const unsigned layer_cheat_recs[LAYER_N_CHEAT_RECS][3] = {%s};\n" % ",".join("{%d,0x%08xu,0x%08xu}" % r for r in flat))
    Path(out).write_text("".join(h))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "layer_data.h")
