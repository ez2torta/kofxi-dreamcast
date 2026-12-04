#!/usr/bin/env python3
"""Banco de pruebas del driver de GD-ROM de la conversión AW->DC: el programa DC en RAM simulada + un BIOS falso con las syscalls de GD-ROM.

Sirve para el driver de megavolt (referencia) y, más adelante, para un driver propio (mismas llamadas, mismas comprobaciones).
Las syscalls siguen la numeración de KOS (r7): 0 enviar, 1 consultar, 2 mainloop, 3 init, 6 transferencia DMA, 7 consultar DMA, 8 abortar.
"""
import importlib.util, struct, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sh4sim

HERE = Path(__file__).resolve().parent
BASE = 0x8C010000
BIOS_VEC = 0x8C0000C0          # puntero al despachador de syscalls del BIOS
BIOS_TRAMP = 0x8C000800        # dirección que contiene el vector (donde se engancha el BIOS falso)
FAD_TRACK03 = 45150            # LBA 45000 + 150
SECTOR = 2048

# entradas del driver DC (megavolt)
INIT, RESET, WRAP, READ, POLL = 0x8C03E410, 0x8C03E510, 0x8C03F12A, 0x8C03F218, 0x8C03F2F8


def load_conv():
    sp = importlib.util.spec_from_file_location("dc_conversion", HERE / "dc_conversion.py")
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def disc_sector(fad):
    """Contenido sintético de un sector del disco: identifica el FAD en cada palabra."""
    return struct.pack("<I", fad & 0xFFFFFFFF) * (SECTOR // 4)


class FakeBios:
    def __init__(self, busy_polls=2, dma_polls=2):
        self.log = []                 # (syscall, args...) en orden
        self.cmds = {}
        self.next_id = 1
        self.busy_polls = busy_polls
        self.dma_polls = dma_polls
        self.fail_cmd28 = False
        self.fail = set()             # códigos de comando que el BIOS rechaza (devuelve id 0)
        self._chk = {}

    def __call__(self, m):
        op, r4, r5 = m.r[7], m.r[4], m.r[5]
        if op == 0:                                    # enviar comando
            cid = self.next_id; self.next_id += 1
            p = [m.rd(r5 + 4 * i, 4) for i in range(4)]
            self.cmds[cid] = {"cmd": r4, "params": p}
            self.log.append(("send", r4, p))
            m.r[0] = 0 if ((self.fail_cmd28 and r4 == 28) or r4 in self.fail) else cid
        elif op == 1:                                  # consultar (numeración de KOS: 0 no existe, 1 procesando, 2 completado, 3 streaming)
            c = self.cmds.get(r4)
            if c is None:
                st = 0
            else:
                c["polls"] = c.get("polls", 0) + 1
                if c.get("aborted"):
                    st = 1 if c.get("abort_polls", 0) < 1 else 0
                    c["abort_polls"] = c.get("abort_polls", 0) + 1
                elif c["polls"] <= self.busy_polls:
                    st = 1
                elif c["cmd"] == 28:
                    st = 3                              # streaming hasta que se aborta
                elif not c.get("reported"):
                    c["reported"] = True; st = 2        # completado se informa una vez; después el pedido ya no existe
                else:
                    st = 0
            for i in range(4): m.wr(r5 + 4 * i, 4, 0)
            self.log.append(("check", r4, st))
            m.r[0] = st
        elif op == 2:
            self.log.append(("mainloop",)); m.r[0] = 0
        elif op == 3:
            self.log.append(("init",)); m.r[0] = 0
        elif op == 6:                                  # transferencia DMA: {destino, largo}
            dest, ln = m.rd(r5, 4), m.rd(r5 + 4, 4)
            c = self.cmds[r4]; fad, cnt = c["params"][0], c["params"][1]
            data = b"".join(disc_sector(fad + i) for i in range(cnt))[:ln]
            m.load(dest, data)
            self.log.append(("dma", dest, ln, fad, cnt)); self._dma = 0; m.r[0] = 0
        elif op == 7:                                  # ¿DMA en curso? 1 = sí
            c = getattr(self, "_dma", 0); self._dma = c + 1
            self.log.append(("dmacheck", c)); m.r[0] = 1 if c < self.dma_polls else 0
        elif op == 8:
            self.log.append(("abort", r4))
            if r4 in self.cmds: self.cmds[r4]["aborted"] = True
            m.r[0] = 0
        else:
            raise sh4sim.Unknown("syscall BIOS %d" % op)


def make_machine(fmem1_dec, bios=None, program=None):
    conv = load_conv()
    img = program if program is not None else conv.build_track04(Path(fmem1_dec).read_bytes())
    m = sh4sim.Sh4()
    m.load(BASE, img[:conv.PAYLOAD])
    m.wr(BIOS_VEC, 4, BIOS_TRAMP)
    bios = bios or FakeBios()
    m.hooks[BIOS_TRAMP] = bios
    m.bios = bios
    m.purges = []
    m.hooks[0x8C04EB9A] = lambda mm: mm.purges.append((mm.r[4], mm.r[5]))          # purga de caché
    def memset(mm):
        mm.load(mm.r[4], bytes([mm.r[5] & 0xFF]) * mm.r[6]); mm.r[0] = mm.r[4]
    m.hooks[0x8C0FC8A0] = memset
    m.hooks[0x8C0390FC] = lambda mm: setattr(mm, "registered", (mm.r[4], mm.r[5], mm.r[6]))   # registro del reader
    return m


def expected_fad(off, flag):
    """Modelo del mapa dirección de ROM -> sector (informe del contrato, adenda 1)."""
    r = off - (0x02000000 if off >= 0x08000000 else 0) - (0x02000000 if off >= 0x10000000 else 0) - (0x02000000 if off >= 0x18000000 else 0)
    return 0xB18A + (34 if flag else 0) + (r >> 11)
