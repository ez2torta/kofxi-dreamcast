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
        self.sr = 0x40000000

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
        elif top == 0x9:                                 # mov.w @(d8*2,PC),Rn
            v = self.rd(pc + 4 + (op & 0xFF) * 2, 2)
            r[n] = (v - 65536 if v & 0x8000 else v) & 0xFFFFFFFF
        elif top == 0x3 and d == 0x8:                    # sub
            r[n] = (r[n] - r[mm]) & 0xFFFFFFFF
        elif op & 0xF0FF == 0x4029:                      # shlr16
            r[n] >>= 16
        elif op & 0xF0FF == 0x0002:                      # stc sr,Rn
            r[n] = self.sr
        elif op & 0xF0FF == 0x400E:                      # ldc Rn,sr
            self.sr = r[n]
        elif op >> 8 == 0xCB:                            # or #imm,R0
            r[0] |= op & 0xFF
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
        elif top == 0x3 and d == 0x0:                    # cmp/eq Rm,Rn
            self.t = int(r[n] == r[mm])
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


COIN_POOL = 0x8C0F4C24         # donde el juego guarda el literal 0xA0600280 (según docs/research/runtime/...-senkosp-reuse-...md)


def put_coin_site(put):
    """El sitio de la lectura de moneda tal como lo deja el port: mov.l @(d,PC),r1 ; mov #15,r0 ; literal 0xA0600280."""
    a = L.COIN_INSN - 2
    put(a, struct.pack("<H", 0xD100 | (COIN_POOL - ((a + 4) & ~3)) // 4))
    put(L.COIN_INSN, L.COIN_INSN_DC)
    put(COIN_POOL, struct.pack("<I", L.COIN_REG))


def fake_image(tables, cheat_mask=0):
    """Memoria con el código parcheado sobre las instrucciones originales del hook."""
    mem = {}
    def put(a, data):
        for i, b in enumerate(data):
            mem[a + i] = b
    put_coin_site(put)
    put(L.HOOK_ADDR, L.HOOK_ORIG)
    put(L.HOOK_POOL, struct.pack("<I", 0xFFFF0000))
    for a, orig in L.TRIG_LITERALS.items():
        put(a, orig)
    for addr, data in L.build_patches(tables, cheat_mask, COIN_POOL).items():
        put(addr, data)
    mem[L.THR_ADDR], mem[L.THR_ADDR + 1] = HI, LO
    return mem


def without_limiter(img):
    """La imagen sin la zona del limitador de moneda: unpatch la deja, es código muerto."""
    b = bytearray(img); a = L.LIMIT_ADDR - L.LOAD_BASE
    b[a:a + L.S.LIMIT_LEN] = bytes(L.S.LIMIT_LEN)
    return bytes(b)


def run_hook(mem, raw, port, lv=0, rv=0, st_l=0, st_r=0):
    """Ejecuta el gancho. lv/rv = valor analógico de L/R; st_l/st_r = byte de estado (histéresis) del hueco."""
    cpu = Sh4(mem)
    cpu.r[15] = 0x8C800000
    slot = port * L.PORT_SLOT
    cpu.wr(cpu.r[15] + 8, 4, slot)       # el juego pasa el hueco de dispositivo (0, 6, 12, 18), no el puerto
    cpu.r[2] = PTR
    cpu.wr(PTR, 2, raw)                  # la rutina de reset mira la palabra cruda en memoria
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
        self.assertEqual(L.CHEAT_RECORDS_ADDR + L.CHEAT_MAX_RECORDS * 8 + 4, L.RESET_ADDR)     # tras el terminador va el reset y luego la moneda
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
        STACK |= {PTR, PTR + 1, PTR + 2, PTR + 3, L.THR_ADDR + 2, L.THR_ADDR + 2 + L.STATE_R_OFF}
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
            extra -= {L.RESET_STATE + k for k in range(4)}          # estado de la rutina de reset, no es un cheat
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
            self.assertEqual(bytes(img), base)                          # sin COIN no se toca la zona del limitador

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


def base_game_image():
    """Imagen mínima del juego del port: gancho, literales de gatillo y el sitio de la moneda con la constante `mov #15,r0`."""
    img = bytearray(L.PAYLOAD_LEN)
    off = lambda a: a - L.LOAD_BASE
    for a, orig in L.TRIG_LITERALS.items():
        img[off(a):off(a) + 4] = orig
    img[off(L.HOOK_ADDR):off(L.HOOK_ADDR) + 6] = L.HOOK_ORIG
    img[off(L.HOOK_POOL):off(L.HOOK_POOL) + 4] = bytes.fromhex("0000ffff")
    def put(a, data):
        img[off(a):off(a) + len(data)] = data
    put_coin_site(put)
    put(L.LIMIT_ADDR - len(L.LIMIT_STUB), L.LIMIT_STUB)
    return img


class Coin(unittest.TestCase):
    """Función COIN: el juego lee la moneda de 0xA0600280 (JAMMA), no del mando. Ver el docstring de layer.py."""
    Z_COIN = {"Z": "COIN", "A": "LK"}
    A_COIN = {"A": "COIN", "X": "LP"}
    BIT_Z, BIT_A = 1 << 8, 1 << 2

    def coin_byte(self, mem):
        """Lo que lee el juego: mov.l @(d,PC),r1 ; mov.b @r1,r0 en el sitio ya parcheado."""
        cpu = Sh4(mem)
        cpu.run(L.COIN_INSN - 2, L.COIN_INSN + 2)
        return cpu.r[0]

    def test_routine_fits_and_encodes(self):
        self.assertEqual(len(L.build_coin_routine()), 60)
        self.assertEqual(L.COIN_ADDR % 4, 0)
        self.assertLessEqual(L.COIN_ADDR + 60, L.CHEAT_END)
        self.assertEqual(L.COIN_WORD % 4, 0)
        self.assertLessEqual(L.COIN_WORD + 4, L.STUB_END)
        self.assertGreaterEqual(L.COIN_WORD, L.STUB_ADDR + L.TAB_OFF + 2 * L.TABLE_SIZE)      # no pisa las tablas
        self.assertGreaterEqual(L.CHEAT_MAX_RECORDS, len(L.cheat_records((1 << len(L.CHEATS)) - 1)))
        # el stub salta a la rutina de moneda; la rutina encadena a cheats o al juego
        self.assertIn(struct.pack("<I", L.LIMIT_ADDR), L.build_stub(coin=True)[0])      # stub -> limitador -> moneda
        self.assertIn(struct.pack("<I", L.COIN_ADDR), L.S.build_coin_limit(L.LIMIT_ADDR, L.COIN_ADDR))
        self.assertNotIn(struct.pack("<I", L.LIMIT_ADDR), L.build_stub()[0])
        self.assertEqual(len(L.build_stub(coin=True)[0]), len(L.build_stub()[0]))
        self.assertEqual(L.build_coin_routine()[-4:], struct.pack("<I", L.RESET_ADDR))
        self.assertEqual(L.build_coin_routine(cheats=True)[-4:], struct.pack("<I", L.CHEAT_ADDR))
        self.assertEqual(L.build_coin_routine()[-8:-4], struct.pack("<I", L.COIN_WORD))

    def test_table_forces_d_high_and_flags_coin(self):
        t = L.table_for(self.Z_COIN)
        self.assertTrue(L.table_has_coin(t))
        self.assertFalse(L.table_has_coin(L.table_for(L.LAYOUTS["japan"])))
        self.assertFalse(L.table_has_coin(bytes(L.TABLE_SIZE)))
        self.assertEqual(struct.unpack_from("<H", t)[0], self.BIT_Z | self.BIT_A | L.COIN_BIT)
        for raw in (0xFFFF, 0xF7FF, 0x0000, 0xFEFF, 0xF6FF):
            out = L.remap_raw(raw, t)
            self.assertEqual(out & L.COIN_BIT == 0, raw & self.BIT_Z == 0)       # D solo baja si se pulsa el botón de la moneda

    def test_stub_sets_the_coin_byte_per_port(self):
        for cheats in (0, 0b11):
            lay = {0: self.Z_COIN, 1: self.A_COIN}
            mem = fake_image(lay, cheats)
            tabs = {p: L.table_for(lay[p]) for p in (0, 1)}
            self.assertEqual(self.coin_byte(mem), L.COIN_IDLE)                    # reposo: sin moneda
            def hook(raw, port):
                w, r2 = run_hook(mem, raw, port)
                self.assertEqual(w, 0xFFFF0000 | L.remap_raw(raw, tabs[port & 1]))   # la palabra sale igual que sin moneda
                self.assertEqual(r2, PTR)
                return self.coin_byte(mem)
            self.assertEqual(hook(0xFFFF & ~self.BIT_Z, 0), 0x0E)                 # P1 pulsa Z: moneda 1P (bit 0 a 0)
            self.assertEqual(hook(0xFFFF, 0), 0x0F)                               # suelta
            self.assertEqual(hook(0xFFFF & ~self.BIT_A, 1), 0x0D)                 # P2 pulsa A: moneda 2P (bit 1 a 0)
            self.assertEqual(hook(0xFFFF & ~self.BIT_Z, 0), 0x0C)                 # las dos a la vez
            self.assertEqual(hook(0xFFFF, 1), 0x0E)                               # P2 suelta, P1 sigue
            self.assertEqual(hook(0xFFFF, 0), 0x0F)
            # C y D no tienen moneda (hueco 12 y 18) aunque usen la tabla de A y B
            self.assertEqual(hook(0xFFFF & ~self.BIT_Z, 2), 0x0F)
            self.assertEqual(hook(0xFFFF & ~self.BIT_A, 3), 0x0F)
            # un botón que no es el de la moneda no la inserta
            self.assertEqual(hook(0xFFFF & ~self.BIT_A, 0), 0x0F)                 # P1: A = LK
            self.assertEqual(hook(0xFFFF & ~(1 << 10), 1), 0x0F)                  # P2: X = LP

    def test_port_without_coin_ignores_a_spurious_d(self):
        # P2 sin COIN en su tabla: un mando que informe D a 0 no puede insertar moneda
        lay = {0: self.Z_COIN, 1: {"A": "LK"}}
        mem = fake_image(lay)
        run_hook(mem, 0xFFFF & ~L.COIN_BIT, 1)
        self.assertEqual(self.coin_byte(mem), L.COIN_IDLE)
        run_hook(mem, 0xFFFF & ~L.COIN_BIT, 0)           # P1 sí tiene COIN pero D lo fuerza a 1 la tabla: tampoco
        self.assertEqual(self.coin_byte(mem), L.COIN_IDLE)

    def test_holding_the_coin_gives_a_single_short_pulse(self):
        mem = fake_image({0: self.Z_COIN, 1: self.A_COIN})
        held = [0xFFFF & ~self.BIT_Z, 0xFFFF & ~self.BIT_A]
        for port in (0, 1):
            seen = []
            for _ in range(300):                                        # 5 s apretada
                run_hook(mem, held[port], port)
                seen.append(self.coin_byte(mem) != L.COIN_IDLE)
            self.assertEqual(seen, [True] * L.COIN_PULSE + [False] * (300 - L.COIN_PULSE))
            run_hook(mem, 0xFFFF, port)                                 # al soltar se rearma
            run_hook(mem, held[port], port)
            self.assertNotEqual(self.coin_byte(mem), L.COIN_IDLE)
            run_hook(mem, 0xFFFF, port)

    def test_triggers_can_be_the_coin(self):
        # L actúa como Z (si la tabla tiene Z): con Z = COIN, L inserta moneda; R es C (E en este layout)
        lay = {0: {"Z": "COIN", "C": "E"}}
        mem = fake_image(lay)
        run_hook(mem, 0xFFFF, 0, lv=0xFF)
        self.assertEqual(self.coin_byte(mem), 0x0E)
        run_hook(mem, 0xFFFF, 0, lv=0)
        self.assertEqual(self.coin_byte(mem), 0x0F)

    def test_cheats_and_coin_both_run(self):
        mem = fake_image({0: self.Z_COIN}, 1)             # cheat 0 = TIME STOP (0x8C35AB38 = 0x10)
        run_hook(mem, 0xFFFF & ~self.BIT_Z, 0)
        self.assertEqual(self.coin_byte(mem), 0x0E)
        self.assertEqual(bytes(mem[0x8C35AB38 + k] for k in range(4)), bytes.fromhex("10000000"))

    def test_registers_preserved(self):
        mem = fake_image({0: self.Z_COIN})
        cpu = Sh4(mem)
        cpu.r[15], cpu.r[2], cpu.r[0] = 0x8C800000, PTR, 0xFFFF & ~self.BIT_Z
        cpu.wr(cpu.r[15] + 8, 4, 0)
        cpu.run(L.HOOK_ADDR, L.HOOK_RET)
        self.assertEqual(cpu.r[2], PTR)
        self.assertEqual(cpu.rd(cpu.r[15], 4), 0xFFFF0000 | L.remap_raw(0xFFFF & ~self.BIT_Z, L.table_for(self.Z_COIN)))

    def test_no_coin_leaves_the_game_alone(self):
        lay = {0: L.LAYOUTS["japan"], 1: L.LAYOUTS["chile"]}
        p = L.build_patches(lay, 0b11)
        for a in (L.COIN_ADDR, L.COIN_WORD, L.COIN_INSN, COIN_POOL):
            self.assertNotIn(a, p)
        self.assertEqual(L.build_stub(cheats=True), L.build_stub(coin=False, cheats=True))
        mem = fake_image(lay, 0b11)
        self.assertEqual(self.coin_byte(mem), 0x0F)                       # sigue leyendo la constante del port (mov #15,r0)
        self.assertEqual(bytes(mem[L.COIN_INSN + k] for k in range(2)), L.COIN_INSN_DC)

    def test_coin_needs_the_game_site(self):
        with self.assertRaises(ValueError):
            L.build_patches({0: self.Z_COIN})

    def test_find_coin_pool(self):
        img = base_game_image()
        self.assertEqual(L.find_coin_pool(img), COIN_POOL)
        self.assertEqual(L.coin_site(img), COIN_POOL)
        off = lambda a: a - L.LOAD_BASE
        bad = bytearray(img); bad[off(COIN_POOL)] ^= 1                           # literal distinto
        self.assertIsNone(L.find_coin_pool(bad))
        with self.assertRaises(SystemExit):
            L.coin_site(bad)
        bad = bytearray(img); bad[off(L.COIN_INSN - 2) + 1] = 0xD2               # carga otro registro (r2): no vale
        self.assertIsNone(L.find_coin_pool(bad))
        bad = bytearray(img); bad[off(L.COIN_INSN):off(L.COIN_INSN) + 2] = L.COIN_INSN_AW   # ya parcheado / AW
        with self.assertRaises(SystemExit):
            L.coin_site(bad)
        far = bytearray(img)                                                       # la carga está fuera de los 64 B de búsqueda
        far[off(L.COIN_INSN - 2):off(L.COIN_INSN)] = bytes(2)
        a = L.COIN_INSN - L.COIN_SCAN - 4
        far[off(a):off(a) + 2] = struct.pack("<H", 0xD100 | (COIN_POOL - ((a + 4) & ~3)) // 4)
        self.assertIsNone(L.find_coin_pool(far))

    def test_apply_and_unpatch_roundtrip(self):
        import tempfile
        img = base_game_image()
        base = bytes(img)
        d = tempfile.mkdtemp()
        src, out = os.path.join(d, "in.iso"), os.path.join(d, "out.iso")
        open(src, "wb").write(base)
        self.assertEqual(L.main(["apply", "--src", src, "--out", out, "--p1", "none", "--p1-coin", "Z", "--p2", "none", "--p2-coin", "A"]), 0)
        got = bytearray(open(out, "rb").read())
        off = lambda a: a - L.LOAD_BASE
        self.assertEqual(bytes(got[off(L.COIN_INSN):off(L.COIN_INSN) + 2]), L.COIN_INSN_AW)
        self.assertEqual(struct.unpack_from("<I", got, off(COIN_POOL))[0], L.COIN_WORD)
        self.assertEqual(got[off(L.COIN_WORD)], L.COIN_IDLE)
        self.assertEqual(bytes(got[off(L.COIN_ADDR):off(L.COIN_ADDR) + 60]), L.build_coin_routine())
        L.unpatch(got)
        self.assertEqual(without_limiter(got), without_limiter(base))
        with self.assertRaises(SystemExit):              # un GDI ya parcheado no vuelve a parchearse
            L.check_original(bytearray(open(out, "rb").read()))

    def test_cli_coin_replaces_a_mapped_button(self):
        import tempfile
        d = tempfile.mkdtemp()
        src = os.path.join(d, "in.iso"); open(src, "wb").write(base_game_image())
        # sobre un layout de 6 botones (japan), COIN en un botón ya mapeado lo sustituye y cabe
        self.assertEqual(L.main(["apply", "--src", src, "--out", os.path.join(d, "o.iso"), "--p1", "japan", "--p1-coin", "Z"]), 0)

    @unittest.skipUnless(os.environ.get("KOFXI_TRACK04"), "sin GDI local")
    def test_real_gdi_coin_site(self):
        """En el juego real: el sitio de la moneda es el esperado y, ya parcheado, el juego lee el byte del stub."""
        with open(os.environ["KOFXI_TRACK04"], "rb") as f:
            img = bytearray(f.read())
        L.check_original(img)
        pool = L.coin_site(img)
        lay = {0: self.Z_COIN, 1: self.A_COIN}
        lo, hi = 0x8C0F4B80, 0x8C0F4C40
        mem = {lo + i: b for i, b in enumerate(img[lo - L.LOAD_BASE:hi - L.LOAD_BASE])}
        for i in range(L.HOOK_ADDR, L.HOOK_POOL + 4):    # el código real alrededor del gancho
            mem[i] = img[i - L.LOAD_BASE]
        for a, d in L.build_patches(lay, 0, pool).items():
            for i, b in enumerate(d):
                mem[a + i] = b
        mem[L.THR_ADDR], mem[L.THR_ADDR + 1] = HI, LO
        self.assertEqual(self.coin_byte(mem), L.COIN_IDLE)
        run_hook(mem, 0xFFFF & ~self.BIT_Z, 0)
        self.assertEqual(self.coin_byte(mem), 0x0E)
        run_hook(mem, 0xFFFF & ~self.BIT_A, 1)
        self.assertEqual(self.coin_byte(mem), 0x0C)
        patched = bytearray(img)
        for a, d in L.build_patches(lay, 0, pool).items():
            patched[a - L.LOAD_BASE:a - L.LOAD_BASE + len(d)] = d
        L.unpatch(patched)
        self.assertEqual(without_limiter(patched), without_limiter(img))


class Hotkeys(unittest.TestCase):
    def test_one_button_two_attacks(self):
        both = {"HP+LP": ("HP", "LP"), "HK+LK": ("HK", "LK"), "LP+LK": ("LP", "LK"), "HP+HK": ("HP", "HK")}
        for fn, parts in both.items():
            self.assertEqual(L.FUNC_OUT[fn], L.FUNC_OUT[parts[0]] | L.FUNC_OUT[parts[1]])
            for btn, src in L.SRC.items():
                mem = fake_image({0: {btn: fn}, 1: {btn: fn}})
                for port in (0, 1):
                    out, _ = run_hook(mem, 0xFFFF & ~src, port)
                    self.assertEqual(out, 0xFFFF0000 | (0xFFFF & ~L.FUNC_OUT[fn]), (fn, btn, port))

    def test_hotkeys_and_coin_on_any_button(self):
        for coin in L.SRC:
            lay = dict(zip([b for b in L.SRC if b != coin], ("HP+LP", "HK+LK", "LP+LK", "HP+HK", "E")))
            lay[coin] = "COIN"
            mem = fake_image({0: lay})
            run_hook(mem, 0xFFFF & ~L.SRC[coin], 0)
            self.assertEqual(mem[L.COIN_WORD], 0x0E, coin)
            run_hook(mem, 0xFFFF, 0)
            self.assertEqual(mem[L.COIN_WORD], L.COIN_IDLE)


class Reset(unittest.TestCase):
    """START+A+B+X+Y durante 1 s en el puerto A -> syscall 0x8C0000E0 con r4 = 1."""
    MENU = 0x8C000800
    HELD = 0xFFFF & ~L.RESET_MASK

    def poll(self, mem, raw, now, port=0):
        """Un sondeo; True si saltó al menú de la consola."""
        cpu = Sh4(mem)
        cpu.r[15], cpu.r[2], cpu.r[0] = 0x8C800000, PTR, raw
        cpu.wr(cpu.r[15] + 8, 4, port * L.PORT_SLOT)
        cpu.wr(PTR, 4, raw)
        cpu.wr(L.RESET_TCNT, 4, now & 0xFFFFFFFF)
        cpu.wr(L.RESET_VEC, 4, self.MENU)
        pc = L.HOOK_ADDR
        for _ in range(3000):
            if pc == self.MENU:
                self.assertEqual(cpu.r[4], 1)
                self.assertEqual(cpu.sr & 0xF0, 0xF0)
                return True
            if pc == L.HOOK_RET:
                self.assertEqual(cpu.r[2], PTR)
                return False
            pc = cpu.step(pc)
        self.fail("no terminó")

    def images(self):
        full = (1 << len(L.CHEATS)) - 1
        return [fake_image(t, m) for t in ({}, {0: {"Z": "COIN"}}, {0: L.LAYOUTS["alt"], 1: {"A": "COIN"}}) for m in (0, full)]

    def test_one_second(self):
        for start in (0xFFFF0000, 5000):                 # 5000: el contador da la vuelta durante la pulsación
            for mem in self.images():
                fired = [f for f in range(120) if self.poll(mem, self.HELD, start - f * 13021)]     # 60 Hz
                self.assertAlmostEqual(fired[0] / 60, 1.0, delta=0.05)

    def test_release_restarts_and_other_buttons_do_nothing(self):
        for mem in self.images():
            t = 0xF0000000
            for f in range(400):                         # se suelta un botón cada 50 sondeos (0,83 s)
                raw = self.HELD | (L.SRC["A"] if f % 50 == 0 else 0)
                self.assertFalse(self.poll(mem, raw, t - f * 13021))
            for bit in (8, 2, 4, 0x200, 0x400):          # falta uno de los cinco
                for f in range(150):
                    self.assertFalse(self.poll(mem, self.HELD | bit, t - f * 13021))

    def test_player2_neither_triggers_nor_cancels(self):
        for mem in self.images():
            self.assertFalse(any(self.poll(mem, self.HELD, 0xF0000000 - f * 13021, 1) for f in range(200)))
            got = False
            for f in range(100):
                got = got or self.poll(mem, self.HELD, 0xE0000000 - f * 13021, 0)
                self.assertFalse(self.poll(mem, 0xFFFF, 0xE0000000 - f * 13021, 1))
            self.assertTrue(got)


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
