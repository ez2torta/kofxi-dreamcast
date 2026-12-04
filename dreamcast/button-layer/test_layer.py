"""Pruebas de layer.py: intérprete mínimo SH-4 sobre el código realmente parcheado.

Ejecutar:  python3 -I dreamcast/button-layer/test_layer.py
Con el GDI local (opcional): KOFXI_TRACK04="King of Fighters XI GDI/track04.iso"
"""
import os
import random
import struct
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layer as L  # noqa: E402

# Layouts SOLO de prueba (ya no están en layouts.json): identidad del port, uno sin Z y un stick con Z = E.
L.LAYOUTS.update({
    "port": {"X": "LP", "Y": "HP", "A": "LK", "B": "HK", "C": "E"},
    "alt": {"A": "LP", "B": "HP", "X": "LK", "Y": "HK", "C": "E"},
    "stick": {"X": "LP", "Y": "HP", "Z": "E", "A": "LK", "B": "HK", "C": "E"},
})


def s32(x):
    x &= 0xFFFFFFFF
    return x - (1 << 32) if x & 0x80000000 else x


class Sh4:
    """Solo las instrucciones que usan el gancho y el stub."""

    def __init__(self, mem):
        self.m = mem              # dict addr -> byte
        self.r = [0] * 16
        self.t = 0

    def rd(self, a, n):
        return int.from_bytes(bytes(self.m.get(a + i, 0) for i in range(n)), "little")

    def wr(self, a, n, v):
        for i, b in enumerate(int(v & ((1 << 8 * n) - 1)).to_bytes(n, "little")):
            self.m[a + i] = b

    def step(self, pc):
        op = self.rd(pc, 2)
        n, mm, d = (op >> 8) & 15, (op >> 4) & 15, op & 15
        r = self.r
        top = op >> 12
        npc = pc + 2
        if top == 0xD:                                   # mov.l @(d8*4,PC),Rn
            r[n] = self.rd(((pc & ~3) + 4) + (op & 0xFF) * 4, 4)
        elif top == 0x5:                                 # mov.l @(d*4,Rm),Rn
            r[n] = self.rd(r[mm] + d * 4, 4)
        elif top == 0xE:                                 # mov #imm,Rn
            v = op & 0xFF
            r[n] = (v - 256 if v & 0x80 else v) & 0xFFFFFFFF
        elif top == 0x7:                                 # add #imm,Rn
            v = op & 0xFF
            r[n] = (r[n] + (v - 256 if v & 0x80 else v)) & 0xFFFFFFFF
        elif top == 0x3 and d == 0xC:                    # add
            r[n] = (r[n] + r[mm]) & 0xFFFFFFFF
        elif top == 0x6 and d == 0x3:                    # mov
            r[n] = r[mm]
        elif top == 0x6 and d == 0x0:                    # mov.b @Rm,Rn (extiende el signo)
            v = self.rd(r[mm], 1)
            r[n] = (v - 256 if v & 0x80 else v) & 0xFFFFFFFF
        elif top == 0x6 and d == 0x1:                    # mov.w @Rm,Rn
            v = self.rd(r[mm], 2)
            r[n] = (v - 65536 if v & 0x8000 else v) & 0xFFFFFFFF
        elif op >> 8 == 0x84:                            # mov.b @(d,Rm),R0
            v = self.rd(r[mm] + d, 1)
            r[0] = (v - 256 if v & 0x80 else v) & 0xFFFFFFFF
        elif op & 0xF0FF == 0x0029:                      # movt Rn
            r[n] = self.t
        elif top == 0x3 and d == 0x2:                    # cmp/hs Rm,Rn
            self.t = int(r[n] >= r[mm])
        elif top == 0x3 and d == 0x6:                    # cmp/hi Rm,Rn
            self.t = int(r[n] > r[mm])
        elif op >> 8 == 0xC8:                            # tst #imm,R0
            self.t = int((r[0] & (op & 0xFF)) == 0)
        elif op & 0xF0FF == 0x4018:                      # shll8
            r[n] = (r[n] << 8) & 0xFFFFFFFF
        elif op & 0xF0FF == 0x4019:                      # shlr8
            r[n] >>= 8
        elif top == 0x2 and d == 0x0:                    # mov.b Rm,@Rn
            self.wr(r[n], 1, r[mm])
        elif top == 0x0 and d == 0xC:                    # mov.b @(R0,Rm),Rn
            v = self.rd(r[0] + r[mm], 1)
            r[n] = (v - 256 if v & 0x80 else v) & 0xFFFFFFFF
        elif top == 0x0 and d == 0x4:                    # mov.b Rm,@(R0,Rn)
            self.wr(r[0] + r[n], 1, r[mm])
        elif top == 0x2 and d == 0xA:                    # xor
            r[n] ^= r[mm]
        elif top == 0x6 and d == 0x2:                    # mov.l @Rm,Rn
            r[n] = self.rd(r[mm], 4)
        elif top == 0x6 and d == 0x5:                    # mov.w @Rm+,Rn
            v = self.rd(r[mm], 2)
            r[n] = (v - 65536 if v & 0x8000 else v) & 0xFFFFFFFF
            r[mm] = (r[mm] + 2) & 0xFFFFFFFF
        elif top == 0x6 and d == 0x6:                    # mov.l @Rm+,Rn
            r[n] = self.rd(r[mm], 4)
            r[mm] = (r[mm] + 4) & 0xFFFFFFFF
        elif top == 0x6 and d == 0x7:                    # not
            r[n] = ~r[mm] & 0xFFFFFFFF
        elif top == 0x2 and d == 0xB:                    # or
            r[n] |= r[mm]
        elif top == 0x2 and d == 0x9:                    # and
            r[n] &= r[mm]
        elif top == 0x2 and d == 0x8:                    # tst
            self.t = int((r[n] & r[mm]) == 0)
        elif top == 0x2 and d == 0x1:                    # mov.w Rm,@Rn
            self.wr(r[n], 2, r[mm])
        elif top == 0x2 and d == 0x2:                    # mov.l Rm,@Rn
            self.wr(r[n], 4, r[mm])
        elif op & 0xF0FF == 0x4008:                      # shll2
            r[n] = (r[n] << 2) & 0xFFFFFFFF
        elif op & 0xF0FF == 0x4000:                      # shll
            r[n] = (r[n] << 1) & 0xFFFFFFFF
        elif op & 0xF0FF == 0x4010:                      # dt
            r[n] = (r[n] - 1) & 0xFFFFFFFF
            self.t = int(r[n] == 0)
        elif top == 0xA:                                 # bra (con ranura de retardo)
            dd = op & 0xFFF
            dd = dd - 4096 if dd & 0x800 else dd
            target = pc + 4 + 2 * dd
            self.step(pc + 2)
            return target
        elif op >> 8 == 0x89:                            # bt
            if self.t:
                dd = op & 0xFF
                dd = dd - 256 if dd & 0x80 else dd
                npc = pc + 4 + 2 * dd
        elif op >> 8 == 0x8B:                            # bf
            if not self.t:
                dd = op & 0xFF
                dd = dd - 256 if dd & 0x80 else dd
                npc = pc + 4 + 2 * dd
        elif op & 0xF0FF == 0x402B:                      # jmp @Rn (con ranura de retardo)
            target = r[n]
            self.step(pc + 2)
            return target
        elif op == 0x0009:
            pass
        else:
            raise AssertionError("opcode no soportado %04x en %08x" % (op, pc))
        return npc

    def run(self, pc, until, limit=2000):
        for _ in range(limit):
            if pc == until:
                return
            pc = self.step(pc)
        raise AssertionError("no terminó")


HI, LO = 0xC0, 0xA0            # umbrales del juego (en BSS; los fija el propio juego al arrancar)
PTR = 0x8C700000               # puntero a la respuesta (resp+8): R en +2, L en +3


def fake_image(tables, cheat_mask=0):
    """Memoria con el código parcheado sobre las instrucciones originales del hook."""
    mem = {}
    def put(a, data):
        for i, b in enumerate(data):
            mem[a + i] = b
    put(L.HOOK_ADDR, L.HOOK_ORIG)
    put(L.HOOK_POOL, struct.pack("<I", 0xFFFF0000))
    for a, orig in L.TRIG_LITERALS.items():
        put(a, orig)
    for addr, data in L.build_patches(tables, cheat_mask).items():
        put(addr, data)
    mem[L.THR_ADDR], mem[L.THR_ADDR + 1] = HI, LO
    return mem


def run_hook(mem, raw, port, lv=0, rv=0, st_l=0, st_r=0):
    """Ejecuta el gancho. lv/rv = valor analógico de L/R; st_l/st_r = byte de estado (histéresis) del hueco."""
    cpu = Sh4(mem)
    cpu.r[15] = 0x8C800000
    slot = port * L.PORT_SLOT
    cpu.wr(cpu.r[15] + 8, 4, slot)       # el juego pasa el hueco de dispositivo (0, 6, 12, 18), no el puerto
    cpu.r[2] = PTR
    cpu.wr(PTR + 3, 1, lv)
    cpu.wr(PTR + 2, 1, rv)
    cpu.wr(L.THR_ADDR + 2 + slot, 1, st_l)
    cpu.wr(L.THR_ADDR + 2 + L.STATE_R_OFF + slot, 1, st_r)
    cpu.r[0] = raw
    cpu.run(L.HOOK_ADDR, L.HOOK_RET)
    return cpu.rd(cpu.r[15], 4), cpu.r[2]


class Layer(unittest.TestCase):
    def test_assembler_encodings(self):
        # codificaciones comprobadas contra el manual SH-4
        self.assertEqual(L.jmp(1), bytes.fromhex("2b41"))
        self.assertEqual(L.mov_l_disp(1, 15, 2), bytes.fromhex("f251"))
        self.assertEqual(L.tst(1, 4), bytes.fromhex("1824"))
        self.assertEqual(L.bf(-9), bytes.fromhex("f78b"))
        self.assertEqual(L.dt(7), bytes.fromhex("1047"))
        self.assertEqual(L.NOP, bytes.fromhex("0900"))

    def test_hook_matches_original_code(self):
        # jmp @r1 + nop reemplazan "or r1,r0 ; mov.l r0,@r15"; el pool lleva la dirección del stub
        p = L.hook_patch()
        self.assertEqual(p[L.HOOK_ADDR + 2], bytes.fromhex("2b410900"))
        self.assertEqual(struct.unpack("<I", p[L.HOOK_POOL])[0], L.STUB_ADDR)

    def test_fits_in_zero_padding(self):
        end = max(a + len(d) for a, d in L.build_patches({}).items() if a == L.STUB_ADDR)
        self.assertLessEqual(end, L.STUB_END)
        self.assertEqual(L.STUB_ADDR % 4, 0)
        self.assertEqual(L.STUB_ADDR + L.TAB_OFF % 4, L.STUB_ADDR)
        # las dos zonas no se pisan entre sí ni con el gancho
        self.assertLessEqual(L.STUB_END, 0x8C010200)
        self.assertLess(L.CHEAT_END, 0x8C03E700)

    def test_empty_table_is_passthrough(self):
        mem = fake_image({})
        for raw in (0xFFFF, 0x0000, 0xFBFB, 0x1234):
            for port in range(4):
                w, r2 = run_hook(mem, raw, port)
                self.assertEqual(w, 0xFFFF0000 | raw)
                self.assertEqual(r2, PTR)       # r2 preservado

    def test_port_layout_is_identity(self):
        # el layout "port" coincide con FUNC_OUT por defecto: no cambia nada salvo C
        for name in ("port",):
            t = L.table_for(L.LAYOUTS[name])
            for raw in range(0, 0x10000, 37):
                self.assertEqual(L.remap_raw(raw, t), raw)

    def test_stub_equals_model(self):
        rnd = random.Random(7)
        for name in ("alt", "stick", "port"):
            lay = {0: L.LAYOUTS[name], 1: L.LAYOUTS["alt"]}
            mem = fake_image(lay)
            tabs = {p: L.table_for(lay.get(p)) for p in range(4)}
            cases = [0xFFFF, 0x0000] + [rnd.randrange(0x10000) for _ in range(300)]
            for raw in cases:
                for port in range(4):
                    w, _ = run_hook(mem, raw, port)
                    self.assertEqual(w, 0xFFFF0000 | L.remap_raw(raw, tabs[port & 1]),   # C y D usan las tablas de A y B
                                     (name, hex(raw), port))

    def test_player2_uses_table_1_not_outside(self):
        # regresión: el juego pasa r6 = 6 para el puerto B; el stub antiguo multiplicaba por 32 y leía fuera de las tablas
        lay = {0: L.LAYOUTS["neogeo-cd"], 1: L.LAYOUTS["chile"]}
        for cheats in (0, 0b11):
            mem = fake_image(lay, cheats)
            for raw in (0xFFFF, 0xFFFF & ~(1 << 2), 0xFFFF & ~(1 << 10), 0xFFFF & ~(1 << 9), 0xFFFF & ~(1 << 1)):
                w0, _ = run_hook(mem, raw, 0)
                w1, _ = run_hook(mem, raw, 1)
                self.assertEqual(w0, 0xFFFF0000 | L.remap_raw(raw, L.table_for(lay[0])))
                self.assertEqual(w1, 0xFFFF0000 | L.remap_raw(raw, L.table_for(lay[1])))
            # A en NEOGEO-CD da LP y en CHILE da HP: los dos jugadores no pueden coincidir
            a = 0xFFFF & ~(1 << 2)
            self.assertNotEqual(run_hook(mem, a, 0)[0], run_hook(mem, a, 1)[0])

    def test_alt_semantics(self):
        t = L.table_for(L.LAYOUTS["alt"])
        # A (bit2) pulsado solo -> sale LP (bit10) pulsado, A deja de contar
        raw = 0xFFFF & ~(1 << 2)
        self.assertEqual(L.remap_raw(raw, t), 0xFFFF & ~(1 << 10))
        # nada pulsado -> nada pulsado
        self.assertEqual(L.remap_raw(0xFFFF, t), 0xFFFF)
        # dirección (bit 4, arriba) intacta
        raw = 0xFFFF & ~(1 << 4)
        self.assertEqual(L.remap_raw(raw, t), raw)

    def test_stick_z_is_e(self):
        t = L.table_for(L.LAYOUTS["stick"])
        self.assertEqual(L.remap_raw(0xFFFF & ~(1 << 8), t), 0xFFFF & ~(1 << 0))
        # Z y C a la vez no dan nada extra
        self.assertEqual(L.remap_raw(0xFFFF & ~((1 << 8) | 1), t), 0xFFFE)

    # ---- cheats por frame ----
    def test_cheat_capacity(self):
        self.assertEqual(L.CHEAT_MAX_RECORDS, (L.CHEAT_END - L.CHEAT_RECORDS_ADDR - 4) // 8)
        self.assertLessEqual(len(L.cheat_records((1 << len(L.CHEATS)) - 1)), L.CHEAT_MAX_RECORDS)
        self.assertEqual(L.CHEAT_ADDR % 4, 0)

    def test_cheat_merge_same_word(self):
        recs = L.cheat_records(0b110)            # SAME CHARS + ALL BOSSES: misma palabra
        self.assertEqual(recs, [(0x8C35AB40, 0xFF, L.K32)])

    def run_cheats(self, mask, raw=0xFFFF, port=0):
        lay = {0: L.LAYOUTS["japan"], 1: L.LAYOUTS["chile"]}
        mem = fake_image(lay, mask)
        before = dict(mem)
        w, r2 = run_hook(mem, raw, port)
        return mem, before, w, r2

    def test_cheat_variant_keeps_remap_and_r2(self):
        rnd = random.Random(11)
        lay = {0: L.LAYOUTS["japan"], 1: L.LAYOUTS["chile"]}
        tabs = {p: L.table_for(lay[p]) for p in (0, 1)}
        mem = fake_image(lay, (1 << len(L.CHEATS)) - 1)
        for raw in [0xFFFF, 0] + [rnd.randrange(0x10000) for _ in range(200)]:
            for port in (0, 1):
                w, r2 = run_hook(mem, raw, port)
                self.assertEqual(w, 0xFFFF0000 | L.remap_raw(raw, tabs[port]), (hex(raw), port))
                self.assertEqual(r2, PTR)
            for port in (2, 3):                   # C y D usan la tabla de A y B (documentado)
                w, _ = run_hook(mem, raw, port)
                self.assertEqual(w, 0xFFFF0000 | L.remap_raw(raw, tabs[port - 2]))

    def test_each_cheat_writes_exactly_its_records(self):
        STACK = set(range(0x8C800000, 0x8C800010))      # pila y entradas que escribe la propia prueba (no el stub)
        STACK |= {PTR + 2, PTR + 3, L.THR_ADDR + 2, L.THR_ADDR + 2 + L.STATE_R_OFF}
        for i, (name, _) in enumerate(L.CHEATS):
            mem, before, _, _ = self.run_cheats(1 << i)
            exp = {}
            for a, v, k in L.cheat_records(1 << i):
                n = 2 if k == L.K16 else 4
                for j, b in enumerate(v.to_bytes(n, "little")):
                    exp[a + j] = b
            for a, b in exp.items():
                self.assertEqual(mem.get(a, 0), b, (name, hex(a)))
            extra = {a for a in mem if a not in before and a not in exp and a not in STACK}
            self.assertEqual(extra, set(), name)
            changed = {a for a in before if mem[a] != before[a] and a not in exp}
            self.assertEqual(changed, set(), name)

    def test_cheat_16bit_does_not_touch_neighbours(self):
        saved = L.CHEATS[:]
        L.CHEATS.append(("TEST16", [(0x8C27CCA4, 112, L.K16)]))
        try:
            mem = fake_image({0: L.LAYOUTS["japan"]}, 1 << (len(L.CHEATS) - 1))
            a = 0x8C27CCA4
            for k in range(8):
                mem[a - 2 + k] = 0xAA
            run_hook(mem, 0xFFFF, 0)
            self.assertEqual([mem[a - 2 + k] for k in range(8)], [0xAA, 0xAA, 112, 0, 0xAA, 0xAA, 0xAA, 0xAA])
        finally:
            L.CHEATS[:] = saved

    def test_cheat_full_32bit_value(self):
        mem, _, _, _ = self.run_cheats(1 << 3)                 # LEADER CMD: 0x20000000
        self.assertEqual(bytes(mem[0x8C35AB3C + k] for k in range(4)), bytes.fromhex("00000020"))

    def test_cheat_off_is_the_validated_stub(self):
        self.assertEqual(L.build_patches({0: L.LAYOUTS["japan"]}, 0), L.build_patches({0: L.LAYOUTS["japan"]}))

    # ---- gatillos: L = Z y R = C, con la histéresis del juego ----
    @staticmethod
    def pressed(v, st):
        """Regla del juego (0x8C021198..): pulsado si v >= alto; en la zona intermedia manda el estado previo."""
        return v >= HI or (v > LO and bool(st))

    def ref_trigger(self, raw, tbl, lv, rv, st_l, st_r):
        allsrc = struct.unpack_from("<H", tbl)[0]
        if self.pressed(lv, st_l):
            raw &= ~((1 << 8) if allsrc & (1 << 8) else 1)   # L = Z; sin Z en el layout, L sigue siendo E (de fábrica)
        if self.pressed(rv, st_r):
            raw &= ~1
        return 0xFFFF0000 | L.remap_raw(raw & 0xFFFF, tbl)

    def test_triggers_match_reference(self):
        vals = (0, 0x7F, 0x80, LO, LO + 1, 0xB0, HI - 1, HI, HI + 1, 0xFF)
        rnd = random.Random(5)
        raws = [0xFFFF, 0xFFFE, 0xFEFF, 0xFEFE, 0x0000] + [rnd.randrange(0x10000) for _ in range(6)]
        for name in ("japan", "chile", "neogeo-cd", "mexico", "stick", "alt", "port"):
            lay = {0: L.LAYOUTS[name], 1: L.LAYOUTS["mexico"]}
            for cheats in (0, 0b11):
                mem = fake_image(lay, cheats)
                for port in range(4):
                    tbl = L.table_for(lay[port & 1])
                    for raw in raws:
                        for lv in vals:
                            for rv in vals:
                                for sl, sr in ((0, 0), (1, 1), (1, 0), (0, 1)):
                                    w, r2 = run_hook(mem, raw, port, lv, rv, sl, sr)
                                    self.assertEqual(w, self.ref_trigger(raw, tbl, lv, rv, sl, sr),
                                                     (name, cheats, port, hex(raw), lv, rv, sl, sr))
                                    self.assertEqual(r2, PTR)

    def test_trigger_hysteresis_cases(self):
        j = {0: L.LAYOUTS["mexico"], 1: L.LAYOUTS["japan"]}       # mexico: Z = HP, C = HK
        mem = fake_image(j)
        HPb, HKb = 1 << 9, 1 << 1
        def out(**kw):
            return run_hook(mem, 0xFFFF, kw.pop("port", 0), **kw)[0] & 0xFFFF
        self.assertEqual(out(), 0xFFFF)                                   # sin gatillos: nada
        self.assertEqual(out(lv=HI), 0xFFFF & ~HPb)                       # L a fondo = Z = HP
        self.assertEqual(out(rv=HI), 0xFFFF & ~HKb)                       # R a fondo = C = HK
        self.assertEqual(out(lv=0xB0), 0xFFFF)                            # zona intermedia sin estado: suelto
        self.assertEqual(out(lv=0xB0, st_l=1), 0xFFFF & ~HPb)             # zona intermedia con estado: pulsado
        self.assertEqual(out(rv=0xB0, st_r=1), 0xFFFF & ~HKb)             # R igual (el juego borraba Z aquí: ya no)
        self.assertEqual(out(lv=LO, st_l=1), 0xFFFF)                      # a o bajo el umbral bajo: suelto aunque haya estado
        self.assertEqual(out(lv=HI, rv=HI), 0xFFFF & ~HPb & ~HKb)
        self.assertEqual(out(port=1, lv=HI), 0xFFFF & ~1)                 # JAPAN: Z = E
        self.assertEqual(out(port=1, rv=HI), 0xFFFF & ~1)                 # JAPAN: C = E
        # el estado de un jugador no afecta al otro
        self.assertEqual(run_hook(mem, 0xFFFF, 1, lv=0xB0, st_l=0)[0] & 0xFFFF, 0xFFFF)

    def test_l_is_e_when_layout_has_no_z(self):
        mem = fake_image({0: L.LAYOUTS["alt"]})                           # alt no tiene Z
        w = run_hook(mem, 0xFFFF, 0, lv=HI)[0] & 0xFFFF
        self.assertEqual(w, 0xFFFF & ~1)                                  # como de fábrica: L = E
        w = run_hook(mem, 0xFFFF, 0, rv=HI)[0] & 0xFFFF
        self.assertEqual(w, 0xFFFF & ~1)                                  # alt: C = E
        mem = fake_image({})                                              # sin layout (CUSTOM sin cambios)
        self.assertEqual(run_hook(mem, 0xFFFF, 0, lv=HI)[0] & 0xFFFF, 0xFFFF & ~1)

    def test_trigger_literals_are_neutralized(self):
        p = L.build_patches({0: L.LAYOUTS["japan"]})
        for a in L.TRIG_LITERALS:
            self.assertEqual(p[a], bytes.fromhex("ffffffff"))

    def test_unpatch_roundtrip(self):
        img = bytearray(L.PAYLOAD_LEN)
        for a, orig in L.TRIG_LITERALS.items():
            img[a - L.LOAD_BASE:a - L.LOAD_BASE + 4] = orig
        img[L.HOOK_ADDR - L.LOAD_BASE:L.HOOK_ADDR - L.LOAD_BASE + 6] = L.HOOK_ORIG
        img[L.HOOK_POOL - L.LOAD_BASE:L.HOOK_POOL - L.LOAD_BASE + 4] = bytes.fromhex("0000ffff")
        base = bytes(img)
        L.check_original(img)
        for mask in (0, 0b1011):
            for a, d in L.build_patches({0: L.LAYOUTS["japan"], 1: L.LAYOUTS["chile"]}, mask).items():
                img[a - L.LOAD_BASE:a - L.LOAD_BASE + len(d)] = d
            self.assertNotEqual(bytes(img), base)
            L.unpatch(img)
            self.assertEqual(bytes(img), base)

    @unittest.skipUnless(os.environ.get("KOFXI_TRACK04"), "sin GDI local")
    def test_real_game_code_matches_original(self):
        """Ejecuta el código REAL del juego (0x8C021190 -> 0x8C021272) en la imagen original y en la parcheada."""
        with open(os.environ["KOFXI_TRACK04"], "rb") as f:
            img = f.read()
        L.check_original(img)
        lo, hi = 0x8C021170, 0x8C0212E0
        def mem_of(patches):
            mem = {lo + i: b for i, b in enumerate(img[lo - L.LOAD_BASE:hi - L.LOAD_BASE])}
            for a, d in patches.items():
                for i, b in enumerate(d):
                    mem[a + i] = b
            mem[L.THR_ADDR], mem[L.THR_ADDR + 1] = HI, LO
            return mem
        def go(mem, raw, port, lv, rv, sl, sr):
            cpu = Sh4(mem)
            cpu.r[15], cpu.r[2], cpu.r[0] = 0x8C800000, PTR, raw
            slot = port * L.PORT_SLOT
            cpu.wr(cpu.r[15] + 8, 4, slot)
            cpu.wr(cpu.r[15] + 4, 4, PTR)
            cpu.wr(PTR + 3, 1, lv); cpu.wr(PTR + 2, 1, rv)
            cpu.wr(L.THR_ADDR + 2 + slot, 1, sl); cpu.wr(L.THR_ADDR + 2 + L.STATE_R_OFF + slot, 1, sr)
            cpu.run(L.HOOK_ADDR, 0x8C021272, 4000)
            # la palabra que el juego deja en @r15 y los bytes de estado que actualiza
            return (cpu.rd(cpu.r[15], 4),
                    cpu.rd(L.THR_ADDR + 2 + slot, 1), cpu.rd(L.THR_ADDR + 2 + L.STATE_R_OFF + slot, 1))
        vals = (0, 0x7F, LO, LO + 1, 0xB0, HI - 1, HI, 0xFF)
        rnd = random.Random(9)
        raws = [0xFFFF, 0xFEFF, 0xFFFE, 0xFBFF, 0xFFFB, 0x0000] + [rnd.randrange(0x10000) for _ in range(5)]
        orig = mem_of({})                                           # juego de fábrica: L y R borran E (y R en zona, Z)
        n = 0
        for name in ("japan", "chile", "neogeo-cd"):               # los tres tienen Z = E y C = E
            lay = {0: L.LAYOUTS[name], 1: L.LAYOUTS[name]}
            tbl = L.table_for(L.LAYOUTS[name])
            patched = mem_of(L.build_patches(lay))
            for port in (0, 1):
                for raw in raws:
                    for lv in vals:
                        for rv in vals:
                            for sl, sr in ((0, 0), (1, 1), (1, 0), (0, 1)):
                                wo, slo, sro = go(orig, raw, port, lv, rv, sl, sr)
                                wp, slp, srp = go(patched, raw, port, lv, rv, sl, sr)
                                self.assertEqual((slo, sro), (slp, srp), "la histéresis debe actualizarse igual")
                                # Con Z = E = C, aplicar la tabla a lo que deja el juego de fábrica es exactamente lo que
                                # deja el stub: L y R dan E tanto en el juego (borra E) como en la capa (Z y C -> E).
                                self.assertEqual(wp & 0xFFFF, L.remap_raw(wo & 0xFFFF, tbl),
                                                 (name, port, hex(raw), lv, rv, sl, sr))
                                self.assertEqual(wp >> 16, wo >> 16)
                                n += 1
        self.assertGreater(n, 1000)

    @unittest.skipUnless(os.environ.get("KOFXI_TRACK04"), "sin GDI local")
    def test_real_gdi_preconditions(self):
        with open(os.environ["KOFXI_TRACK04"], "rb") as f:
            img = f.read()
        L.check_original(img)
        # un único cargador del literal 0x8C0211D8 (modo D de PC-relativo) en todo el código
        loaders = []
        for a in range(0x8C010000, 0x8C108B68, 2):
            op = struct.unpack_from("<H", img, a - L.LOAD_BASE)[0]
            if op >> 12 == 0xD and ((a & ~3) + 4 + (op & 0xFF) * 4) == L.HOOK_POOL:
                loaders.append(hex(a))
        self.assertEqual(loaders, [hex(L.HOOK_ADDR)])


class LayoutsJson(unittest.TestCase):
    def test_menu_and_layouts_loaded_from_json(self):
        self.assertEqual(L.MENU[0], "japan")
        self.assertEqual(L.MENU[:4], ["japan", "chile", "neogeo-cd", "mexico"])
        for n in L.MENU:
            self.assertIn(n, L.LAYOUTS)

    def test_validation_rejects_bad_files(self):
        import json, tempfile
        good = json.loads(open(L.__file__.replace("layer.py", "layouts.json"), encoding="utf-8").read())
        def load(d):
            with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
                json.dump(d, f)
            return L.load_layouts(f.name)
        load(good)
        for mut in (lambda d: d["layouts"]["japan"]["map"].update(Q="LP"), lambda d: d["layouts"]["japan"]["map"].update(A="PUNCH"),
                    lambda d: d["menu"].append("nope"), lambda d: d["menu"].append("japan"), lambda d: d.update(menu=[]),
                    lambda d: d["layouts"]["japan"].update(map={})):
            d = json.loads(json.dumps(good)); mut(d)
            with self.assertRaises(ValueError):
                load(d)


if __name__ == "__main__":
    unittest.main()
