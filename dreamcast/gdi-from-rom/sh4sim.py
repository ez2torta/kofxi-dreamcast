#!/usr/bin/env python3
"""Intérprete SH-4 mínimo (enteros) para probar en el PC el driver de GD-ROM de la conversión AW->DC (R3 del plan del driver propio).

No es un emulador: ejecuta código de enteros con ranuras de retardo, memoria plana (RAM de Dreamcast, 16 MiB) y *ganchos* por dirección
(para sustituir funciones externas como memset o el BIOS). Una instrucción desconocida lanza `Unknown`: nunca se ignora en silencio.
"""
import struct

RAM_PHYS = 0x0C000000
RAM_SIZE = 0x01000000


class Unknown(Exception):
    pass


def s32(x):
    x &= 0xFFFFFFFF
    return x - (1 << 32) if x & 0x80000000 else x


class Sh4:
    def __init__(self):
        self.ram = bytearray(RAM_SIZE)
        self.r = [0] * 16
        self.pr = 0
        self.pc = 0
        self.t = 0
        self.macl = 0
        self.hooks = {}          # dirección -> f(m); la función emula una llamada y NO debe tocar pc
        self.mmio_writes = []    # (addr, size, valor) fuera de la RAM
        self.steps = 0

    # --- memoria -------------------------------------------------------
    def _off(self, a):
        p = a & 0x1FFFFFFF
        if RAM_PHYS <= p < RAM_PHYS + RAM_SIZE:
            return p - RAM_PHYS
        return None

    def rd(self, a, n):
        o = self._off(a)
        if o is None:
            return 0
        if o + n > RAM_SIZE:
            raise Unknown("lectura fuera de RAM %08x" % a)
        return int.from_bytes(self.ram[o:o + n], "little")

    def wr(self, a, n, v):
        o = self._off(a)
        v &= (1 << (8 * n)) - 1
        if o is None:
            self.mmio_writes.append((a & 0xFFFFFFFF, n, v))
            return
        self.ram[o:o + n] = v.to_bytes(n, "little")

    def load(self, a, data):
        o = self._off(a)
        self.ram[o:o + len(data)] = data

    def read_bytes(self, a, n):
        o = self._off(a)
        return bytes(self.ram[o:o + n])

    # --- ejecución -----------------------------------------------------
    def call(self, addr, args=(), sp=0x8C0F0000, limit=2_000_000, ret=0x8C0000F0):
        """Llama a una función como lo haría `jsr`: r4..r7 = args, pr = ret; devuelve r0."""
        for i, v in enumerate(args):
            self.r[4 + i] = v & 0xFFFFFFFF
        self.r[15] = sp
        self.pr = ret
        self.pc = addr
        n = 0
        while self.pc != ret:
            self.step()
            n += 1
            if n > limit:
                raise Unknown("límite de instrucciones en %08x" % self.pc)
        return self.r[0]

    def _delay(self, target):
        """Ejecuta la ranura de retardo (la instrucción siguiente) y salta a target."""
        slot = self.pc + 2
        self.pc = slot
        self._exec(self.rd(slot, 2), in_slot=True)
        self.pc = target & 0xFFFFFFFF

    def step(self):
        h = self.hooks.get(self.pc)
        if h:
            h(self)
            self.pc = self.pr
            return
        op = self.rd(self.pc, 2)
        self._exec(op, in_slot=False)

    def _exec(self, op, in_slot):
        self.steps += 1
        r = self.r
        pc = self.pc
        n, m, d4 = (op >> 8) & 15, (op >> 4) & 15, op & 15
        i8 = op & 0xFF
        top = op >> 12
        nxt = pc + 2
        M = 0xFFFFFFFF
        if op == 0x0009:                                   # nop
            pass
        elif op == 0x000B:                                 # rts
            self._delay(self.pr); return
        elif op == 0x0008:                                 # clrt
            self.t = 0
        elif op == 0x0018:                                 # sett
            self.t = 1
        elif top == 0xE:                                   # mov #imm,Rn
            r[n] = (i8 - 256 if i8 & 0x80 else i8) & M
        elif top == 0x7:                                   # add #imm,Rn
            r[n] = (r[n] + (i8 - 256 if i8 & 0x80 else i8)) & M
        elif top == 0x6:
            if d4 == 3: r[n] = r[m]
            elif d4 == 0: v = self.rd(r[m], 1); r[n] = (v - 256 if v & 0x80 else v) & M
            elif d4 == 1: v = self.rd(r[m], 2); r[n] = (v - 65536 if v & 0x8000 else v) & M
            elif d4 == 2: r[n] = self.rd(r[m], 4)
            elif d4 == 4:
                v = self.rd(r[m], 1); r[n] = (v - 256 if v & 0x80 else v) & M
                if n != m: r[m] = (r[m] + 1) & M
            elif d4 == 5:
                v = self.rd(r[m], 2); r[n] = (v - 65536 if v & 0x8000 else v) & M
                if n != m: r[m] = (r[m] + 2) & M
            elif d4 == 6:
                v = self.rd(r[m], 4); r[n] = v
                if n != m: r[m] = (r[m] + 4) & M
            elif d4 == 7: r[n] = ~r[m] & M
            elif d4 == 0xB: r[n] = -r[m] & M
            elif d4 == 0xC: r[n] = r[m] & 0xFF
            elif d4 == 0xD: r[n] = r[m] & 0xFFFF
            elif d4 == 0xE: v = r[m] & 0xFF; r[n] = (v - 256 if v & 0x80 else v) & M
            elif d4 == 0xF: v = r[m] & 0xFFFF; r[n] = (v - 65536 if v & 0x8000 else v) & M
            elif d4 == 8: r[n] = (r[m] & 0xFFFF0000) | ((r[m] & 0xFF) << 8) | ((r[m] >> 8) & 0xFF)
            elif d4 == 9: r[n] = ((r[m] & 0xFFFF) << 16) | (r[m] >> 16)
            else: raise Unknown("op %04x @%08x" % (op, pc))
        elif top == 0x2:
            if d4 == 0: self.wr(r[n], 1, r[m])
            elif d4 == 1: self.wr(r[n], 2, r[m])
            elif d4 == 2: self.wr(r[n], 4, r[m])
            elif d4 == 4: r[n] = (r[n] - 1) & M; self.wr(r[n], 1, r[m])
            elif d4 == 5: r[n] = (r[n] - 2) & M; self.wr(r[n], 2, r[m])
            elif d4 == 6: v = r[m]; r[n] = (r[n] - 4) & M; self.wr(r[n], 4, v)
            elif d4 == 8: self.t = int((r[n] & r[m]) == 0)
            elif d4 == 9: r[n] = r[n] & r[m]
            elif d4 == 0xA: r[n] = r[n] ^ r[m]
            elif d4 == 0xB: r[n] = r[n] | r[m]
            else: raise Unknown("op %04x @%08x" % (op, pc))
        elif top == 0x3:
            if d4 == 0: self.t = int(r[n] == r[m])
            elif d4 == 2: self.t = int(r[n] >= r[m])
            elif d4 == 3: self.t = int(s32(r[n]) >= s32(r[m]))
            elif d4 == 6: self.t = int(r[n] > r[m])
            elif d4 == 7: self.t = int(s32(r[n]) > s32(r[m]))
            elif d4 == 8: r[n] = (r[n] - r[m]) & M
            elif d4 == 0xC: r[n] = (r[n] + r[m]) & M
            else: raise Unknown("op %04x @%08x" % (op, pc))
        elif top == 0x1:                                   # mov.l Rm,@(d,Rn)
            self.wr(r[n] + d4 * 4, 4, r[m])
        elif top == 0x5:                                   # mov.l @(d,Rm),Rn
            r[n] = self.rd(r[m] + d4 * 4, 4)
        elif top == 0x9:                                   # mov.w @(d,pc),Rn
            v = self.rd(pc + 4 + i8 * 2, 2); r[n] = (v - 65536 if v & 0x8000 else v) & M
        elif top == 0xD:                                   # mov.l @(d,pc),Rn
            r[n] = self.rd(((pc + 4) & ~3) + i8 * 4, 4)
        elif top == 0x8:
            sub = n
            if sub == 0x0: self.wr(r[m] + d4, 1, r[0])
            elif sub == 0x1: self.wr(r[m] + d4 * 2, 2, r[0])
            elif sub == 0x4: v = self.rd(r[m] + d4, 1); r[0] = (v - 256 if v & 0x80 else v) & M
            elif sub == 0x5: v = self.rd(r[m] + d4 * 2, 2); r[0] = (v - 65536 if v & 0x8000 else v) & M
            elif sub == 0x8: self.t = int(r[0] == ((i8 - 256 if i8 & 0x80 else i8) & M))
            elif sub in (0x9, 0xB, 0xD, 0xF):
                disp = (i8 - 256 if i8 & 0x80 else i8)
                tgt = pc + 4 + disp * 2
                take = self.t if sub in (0x9, 0xD) else 1 - self.t
                if sub in (0xD, 0xF):                      # con ranura de retardo
                    if take:
                        self._delay(tgt); return
                    self.pc = pc + 2                       # la ranura se ejecuta igual
                    self._exec(self.rd(pc + 2, 2), True)
                    self.pc = pc + 4; return
                if take:
                    self.pc = tgt & M; return
            else: raise Unknown("op %04x @%08x" % (op, pc))
        elif top == 0xA:                                   # bra
            d = op & 0xFFF; d = d - 0x1000 if d & 0x800 else d
            self._delay(pc + 4 + d * 2); return
        elif top == 0xB:                                   # bsr
            d = op & 0xFFF; d = d - 0x1000 if d & 0x800 else d
            self.pr = (pc + 4) & M
            self._delay(pc + 4 + d * 2); return
        elif top == 0xC:
            sub = n
            if sub == 0x7: r[0] = ((pc + 4) & ~3) + i8 * 4            # mova
            elif sub == 0x8: self.t = int((r[0] & i8) == 0)
            elif sub == 0x9: r[0] &= i8
            elif sub == 0xA: r[0] ^= i8
            elif sub == 0xB: r[0] |= i8
            else: raise Unknown("op %04x @%08x" % (op, pc))
        elif top == 0x4:
            lo = op & 0xFF
            if lo == 0x00: self.t = (r[n] >> 31) & 1; r[n] = (r[n] << 1) & M
            elif lo == 0x01: self.t = r[n] & 1; r[n] >>= 1
            elif lo == 0x08: r[n] = (r[n] << 2) & M
            elif lo == 0x09: r[n] >>= 2
            elif lo == 0x18: r[n] = (r[n] << 8) & M
            elif lo == 0x19: r[n] >>= 8
            elif lo == 0x28: r[n] = (r[n] << 16) & M
            elif lo == 0x29: r[n] >>= 16
            elif lo == 0x10: r[n] = (r[n] - 1) & M; self.t = int(r[n] == 0)
            elif lo == 0x11: self.t = int(s32(r[n]) >= 0)
            elif lo == 0x15: self.t = int(s32(r[n]) > 0)
            elif lo == 0x0B:                               # jsr
                self.pr = (pc + 4) & M
                self._delay(r[n]); return
            elif lo == 0x2B:                               # jmp
                self._delay(r[n]); return
            elif lo == 0x22: r[n] = (r[n] - 4) & M; self.wr(r[n], 4, self.pr)   # sts.l pr,@-Rn
            elif lo == 0x26: self.pr = self.rd(r[n], 4); r[n] = (r[n] + 4) & M  # lds.l @Rn+,pr
            elif lo == 0x2A: self.pr = r[n]                                     # lds Rn,pr
            else: raise Unknown("op %04x @%08x" % (op, pc))
        elif top == 0x0:
            lo = op & 0xFF
            if lo == 0x2A: r[n] = self.pr                  # sts pr,Rn
            elif lo == 0x29: r[n] = self.t                 # movt
            elif d4 == 4: self.wr(r[n] + r[0], 1, r[m])
            elif d4 == 5: self.wr(r[n] + r[0], 2, r[m])
            elif d4 == 6: self.wr(r[n] + r[0], 4, r[m])
            elif d4 == 0xC: v = self.rd(r[m] + r[0], 1); r[n] = (v - 256 if v & 0x80 else v) & M
            elif d4 == 0xD: v = self.rd(r[m] + r[0], 2); r[n] = (v - 65536 if v & 0x8000 else v) & M
            elif d4 == 0xE: r[n] = self.rd(r[m] + r[0], 4)
            elif d4 == 7: self.macl = (r[n] * r[m]) & M
            elif lo == 0x1A: r[n] = self.macl
            else: raise Unknown("op %04x @%08x" % (op, pc))
        else:
            raise Unknown("op %04x @%08x" % (op, pc))
        self.pc = (nxt) & M
