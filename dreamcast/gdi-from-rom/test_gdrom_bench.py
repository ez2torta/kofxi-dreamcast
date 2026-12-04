#!/usr/bin/env python3
"""Pruebas del driver de GD-ROM de megavolt sobre el BIOS falso: validan el modelo del contrato (informe adenda 1)."""
import os, sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gdrom_bench as B

ROOT = Path(__file__).resolve().parents[2]
FMEM1 = Path(os.environ.get("KOFXI_FMEM1", ROOT / "build" / "gdi-from-rom" / "cache" / "ax3201p01.fmem1.dec"))
DEST = 0x8C200000


@unittest.skipUnless(FMEM1.exists() and (Path(__file__).with_name("dc_conversion.json")).exists(), "falta el programa descifrado (make dc-roms) o la conversión")
class Megavolt(unittest.TestCase):
    def machine(self, **kw):
        return B.make_machine(FMEM1, B.FakeBios(**kw))

    def read(self, m, dest, flag, off, ln):
        return m.call(B.READ, (dest, flag, off, ln))

    def test_read_sector_and_count_follow_the_model(self):
        for off, flag, ln in ((0, 0, 0x800), (0x1000, 0, 0x1800), (0x08000000, 0, 0x800), (0x0E000000, 0, 0x4000),
                              (0x10000000, 0, 0x800), (0x0FFEF000, 3, 0x3000), (0x4000, 3, 0x800)):
            m = self.machine()
            self.assertEqual(self.read(m, DEST, flag, off, ln), 0, (off, flag))
            sends = [e for e in m.bios.log if e[0] == "send"]
            self.assertEqual(len(sends), 1)
            fad, cnt = sends[0][2][0], sends[0][2][1]
            self.assertEqual(sends[0][1], 28)
            self.assertEqual(fad, B.expected_fad(off, flag), hex(off))
            self.assertEqual(cnt, (ln >> 11) + 1, "lee un sector de más (ln>>11)+1")
            want = b"".join(B.disc_sector(fad + i) for i in range(cnt))[:ln]
            self.assertEqual(m.read_bytes(DEST, ln), want)
            self.assertEqual(m.rd(0x8C148150, 4), 1, "bandera de DMA activo")

    def test_fad_matches_track03_layout(self):
        # AW 0 = inicio de mrom1 (tras los 300 sectores de cabecera) y flag=3 + 0x0FFEF000 = cola de track03
        self.assertEqual((B.expected_fad(0, 0) - B.FAD_TRACK03) * 2048, 0x96000)
        self.assertEqual((B.expected_fad(0x0FFEF000, 3) - B.FAD_TRACK03) * 2048, 0x96000 + 7 * 32 * 2**20)

    def test_errors(self):
        m = self.machine(); self.assertEqual(self.read(m, DEST + 4, 0, 0, 0x800) & 0xFFFFFFFF, 0xFFFFFFFD, "destino desalineado = -3")
        m = self.machine(); self.assertEqual(self.read(m, DEST, 0, 0, 0x810) & 0xFFFFFFFF, 0xFFFFFFFD, "largo no múltiplo de 32 = -3")
        m = self.machine(); m.wr(0x8C148150, 4, 1)
        self.assertEqual(self.read(m, DEST, 0, 0, 0x800) & 0xFFFFFFFF, 0xFFFFFFFF, "DMA activo = -1")
        m = self.machine(); m.wr(0x8C148154, 4, 1)
        self.assertEqual(self.read(m, DEST, 0, 0, 0x800) & 0xFFFFFFFF, 0xFFFFFFFF, "operación ocupada = -1")

    def test_cache_purge_only_outside_p2_p4(self):
        m = self.machine(); self.read(m, 0x8C200000, 0, 0, 0x800); self.assertEqual(len(m.purges), 1)
        m = self.machine(); self.read(m, 0xAC200000, 0, 0, 0x800); self.assertEqual(len(m.purges), 0, "P2 no se purga")

    def test_poll_returns_zero_while_dma_runs_then_one(self):
        m = self.machine(dma_polls=2); self.read(m, DEST, 0, 0, 0x800)
        got = [m.call(B.POLL) for _ in range(4)]
        self.assertEqual(got[:2], [0, 0]); self.assertEqual(got[2], 1)
        self.assertEqual(m.rd(0x8C148150, 4), 0, "poll limpia la bandera al terminar")

    def test_wrap_scales_by_64_and_reads_from_sector_start(self):
        m = self.machine(); self.assertEqual(m.call(B.WRAP, (DEST, 0x20, 0x20)), 0)   # record 0x20 = byte 0x800
        send = [e for e in m.bios.log if e[0] == "send"][0]
        self.assertEqual(send[2][0], B.expected_fad(0x20 * 64, 0))
        self.assertEqual(send[2][1], (0x20 * 64 >> 11) + 1)
        m = self.machine(); self.assertEqual(m.call(B.WRAP, (DEST, 5, 0)), 0, "contador 0 devuelve 0 sin leer")
        self.assertFalse([e for e in m.bios.log if e[0] == "send"])

    def test_wrap_unaligned_record_reads_from_the_sector_start(self):
        """Limitación observada: el offset no se corrige dentro del sector (record 5 = byte 0x140)."""
        m = self.machine(); m.call(B.WRAP, (DEST, 5, 0x20))
        fad = [e for e in m.bios.log if e[0] == "send"][0][2][0]
        self.assertEqual(fad, B.expected_fad(0, 0), "mismo sector que el record 0: los 0x140 bytes iniciales se ignoran")
        self.assertEqual(m.read_bytes(DEST, 4), B.disc_sector(fad)[:4])

    def test_init_loads_nvram_block_from_track_tail(self):
        m = self.machine()
        self.assertEqual(m.call(B.INIT, (0x2C, 0x8C300000)), 0)
        self.assertEqual(m.rd(0x8C121E58, 4), 0x12345678, "bandera de init")
        dma = [e for e in m.bios.log if e[0] == "dma"]
        self.assertEqual(len(dma), 1)
        _, dest, ln, fad, cnt = dma[0]
        self.assertEqual((dest, ln, cnt), (0x8C004000, 0x3000, 7))
        self.assertEqual(fad, B.expected_fad(0x0FFEF000, 3))
        self.assertEqual(m.call(B.INIT, (0x2C, 0x8C300000)), 0, "segunda init: ya inicializado")
        self.assertEqual(len([e for e in m.bios.log if e[0] == "dma"]), 1)

    def test_init_rejects_bad_arguments(self):
        m = self.machine(); self.assertEqual(m.call(B.INIT, (0x2C, 0)) & 0xFFFFFFFF, 0xFFFFFFF6)       # -10
        m = self.machine(); self.assertEqual(m.call(B.INIT, (0x2C, 0x8C300010)) & 0xFFFFFFFF, 0xFFFFFFFD)  # -3


if __name__ == "__main__":
    unittest.main()
