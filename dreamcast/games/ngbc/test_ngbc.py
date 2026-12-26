#!/usr/bin/env python3
"""Ejecuta en un intérprete SH-4 las rutinas reales de NGBC (mando y moneda) con la capa aplicada por el C del loader. Adaptado de
ngbc-dreamcast (MIT, ver LICENSE).

  python3 -I test_ngbc.py [programa descifrado de NGBC]      por defecto, el de la caché de roms.py; sin él se omite
"""
import os, random, struct, subprocess, sys, tempfile
from pathlib import Path
here = Path(__file__).resolve().parent; root = here.parents[2]
sys.path[:0] = [str(here), str(here.parent), str(root / "dreamcast" / "gdi-from-rom")]
import layer as L, sh4sim
from registry import build_ngbc_track04

dec = [Path(sys.argv[1])] if len(sys.argv) > 1 else sorted((root / "build" / "gdi-from-rom" / "cache").glob("ax3301p01.fmem1.*.dec"))
if not dec:
    print("OMITIDO: pruebas de NGBC sobre el juego real (falta descifrar la ROM: make dc-roms GAME=ngbc)"); sys.exit()
T = build_ngbc_track04(dec[0].read_bytes()); tmp = tempfile.mkdtemp()
Path(tmp, "t4").write_bytes(T)
subprocess.check_call([sys.executable, "-I", str(root / "dreamcast/loader/gen_layer_header.py"), str(root / "dreamcast/loader/layer_data_ngbc.h"), "ngbc"])
subprocess.check_call(["gcc", "-Wall", "-Wno-unused-function", "-Werror", "-o", tmp + "/a", str(here / "test_apply.c")])
COIN = L.LAYOUTS[L.COIN_LAYOUT]


def image(l1, l2, args=None):
    """Imagen parcheada por el C; debe ser igual a la que arma layer.py. Un botón ausente del layout = STOCK."""
    args = args or ["f"] + [str(L.FUNCS.index(l[b]) if b in l else len(L.FUNCS)) for l in (l1, l2) for b in L.BTN]
    subprocess.check_call([tmp + "/a", tmp + "/t4", tmp + "/o"] + args); img = Path(tmp, "o").read_bytes()
    ref = bytearray(T)
    for a, n, _ in L.edits(): ref[a - L.LOAD_BASE:a - L.LOAD_BASE + len(n)] = n
    o = L.TABLES_ADDR - L.LOAD_BASE; ref[o:o + 64] = L.table_for(l1) + L.table_for(l2)
    assert ref == img, "C y layer.py difieren"
    return img


class M(sh4sim.Sh4):
    clock = 0
    def rd(self, a, n):
        return self.clock if a & 0x1FFFFFFF == 0x1FD8000C else super().rd(a, n)
def machine(img):
    m = M(); m.load(0x8C010000, img[:L.PAYLOAD_LEN]); m.wr(L.THR_ADDR, 1, 0xC0); m.wr(L.THR_ADDR + 1, 1, 0xA0); m.clock = 0xF0000000
    return m
DEV, RESP = 0x8C700000, 0x8C701000; WORD = {0: 0x8C166D68, 6: 0x8C166EA0}
def poll(m, slot, pressed=(), lt=0, rt=0, extra=0):
    raw = 0xFFFF
    for b in pressed: raw &= ~L.SRC[b]
    raw &= ~extra
    dev = WORD.get(slot, DEV) - 8
    m.wr(RESP + 8, 4, RESP + 0x100); m.load(RESP + 0x100, bytes(8) + struct.pack("<H", raw) + bytes([rt, lt, 128, 128, 128, 128]))
    m.wr(RESP + 8, 4, RESP + 0x100)
    regs = {i: 0x11110000 + i for i in range(8, 15)}
    for k, v in regs.items(): m.r[k] = v
    m.call(0x8C022120, (dev, RESP, slot), sp=0x8C780000)
    assert all(m.r[k] == v for k, v in regs.items()) and m.r[15] == 0x8C780000
    return ~m.rd(dev + 8, 4) & 0xFFFFFFFF if m.rd(0x8C167240, 4) else m.rd(dev + 8, 4)
def coin(m):
    m.call(0x8C11BBC4, (), sp=0x8C780000); return m.rd(0x8C4654F5, 1), m.rd(0x8C4654F4, 1)
rnd = random.Random(1); n = 0
PULSE = L.COIN_PULSE
fixed = [(COIN, COIN, None), ({}, {}, None)] + [(L.LAYOUTS[a], L.LAYOUTS[L.MENU[(i + 1) % len(L.MENU)]], ["p", str(i), str((i + 1) % len(L.MENU))]) for i, a in enumerate(L.MENU)]
for k in range(len(fixed) + 40):
    if k < len(fixed):
        l1, l2, args = fixed[k]
    else:
        (l1, l2), args = [{b: rnd.choice(L.FUNCS) for b in L.BTN if rnd.random() < .85} for _ in range(2)], None
    ls = (l1, l2)
    m = machine(image(l1, l2, args)); m.wr(0x8C167240, 4, k & 1); hist = {}; held = {}
    for _ in range(150):
        slot = rnd.choice((0, 6)); p = [b for b in L.BTN if rnd.random() < .3]; lt, rt = rnd.choice((0, 0xA5, 255)), rnd.choice((0, 0xA5, 255))
        ex = rnd.choice((0, 8, 16, 32, 64, 128, 1 << 11))
        hl, hr = hist.get(slot, (0, 0)); hl = lt >= 0xC0 or (lt > 0xA0 and hl); hr = rt >= 0xC0 or (rt > 0xA0 and hr); hist[slot] = hl, hr
        lay = ls[slot // 6]
        eff = set(p) | ({"Z"} if hl and "Z" in lay else set()) | ({"C"} if hr else set())
        want = ex & 0xF8
        if hl and "Z" not in lay:                      # Z en STOCK: L es C (E de fábrica), que a su vez puede estar remapeado
            eff.add("C")
        for b in eff: want |= L.FUNC_OUT[lay[b]] if b in lay else L.SRC[b]
        got = poll(m, slot, p, lt, rt, ex) & 0xFFFF
        assert got == want & ~L.COIN_BIT, (ls, slot, p, lt, rt, hex(got), hex(want))
        held[slot] = held.get(slot, 0) + 1 if want & L.COIN_BIT else 0
        assert m.rd(L.COIN_STATE + slot, 1) == (0 < held[slot] <= PULSE), (slot, held[slot]); n += 1
print("OK: %d lecturas del mando (%d configuraciones: menú, STOCK y al azar; 2 jugadores, L/R, hotkeys); C == layer.py" % (n, len(fixed) + 40))
m = machine(image(COIN, COIN))
for slot, bit in ((0, 1), (6, 2)):
    coin(m); pulses = 0
    for lt in (0, 255, 255, 255, 0, 0, 255, 0):
        poll(m, slot, (), lt); st, edge = coin(m); assert st == (bit if lt else 0), (slot, lt, st, edge)
        pulses += bool(edge & bit) if lt else 0
    print("OK: P%d, 2 pulsaciones de L ->" % (slot // 6 + 1), "pulsos", pulses)
    assert pulses
m = machine(image(COIN, COIN))
for slot, bit in ((0, 1), (6, 2)):
    coin(m); seen = []; pulses = 0
    for _ in range(600):                           # 10 s apretada
        poll(m, slot, (), 255); st, edge = coin(m); seen.append(st); pulses += bool(edge & bit and st)
    assert seen == [bit] * PULSE + [0] * (600 - PULSE) and pulses == 1, (slot, pulses, seen[:20])
    poll(m, slot); coin(m); poll(m, slot, (), 255); assert coin(m)[0] == bit
    poll(m, slot); coin(m)
    print("OK: P%d, moneda apretada 10 s -> un solo pulso de %d lecturas; al soltar vuelve a contar" % (slot // 6 + 1, PULSE))
m = machine(image(COIN, COIN)); hit = []
class Done(Exception): pass
def rec(mm): hit.append(1); raise Done
m.hooks[0x8C010140] = rec
def combo(t):
    for i in range(int(t * 60)):
        m.clock = (m.clock - 781250 // 60) & 0xFFFFFFFF
        try: poll(m, 0, ("A", "B", "X", "Y"), extra=8)
        except Done: return i / 60
    return None
poll(m, 0); assert combo(.9) is None; poll(m, 0); r = combo(1.2); assert r and .95 < r < 1.1
print("OK: el reset salta a los %.2f s y no antes" % r)
