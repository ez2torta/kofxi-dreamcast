#!/usr/bin/env python3
"""Driver de GD-ROM PROPIO (experimental) frente al de referencia (megavolt) sobre el mismo BIOS falso.

Casi todas las pruebas corren sobre AMBOS drivers (mismo contrato); las diferencias deliberadas se prueban aparte. Necesita sh-elf-as (KOS).
"""
import os, shutil, sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gdrom_bench as B
import own_driver as O

ROOT = Path(__file__).resolve().parents[2]
FMEM1 = Path(os.environ.get("KOFXI_FMEM1", ROOT / "build" / "gdi-from-rom" / "cache" / "ax3201p01.fmem1.dec"))
DEST = 0x8C200000
READY = FMEM1.exists() and shutil.which("sh-elf-as") and Path(__file__).with_name("dc_conversion.json").exists()
CACHE = {}


def images():
    if not CACHE:
        conv = B.load_conv()
        fm = FMEM1.read_bytes()
        CACHE["megavolt"] = conv.build_track04(fm)
        CACHE["own"] = O.build_track04_own(fm)
    return CACHE


def machine(which, **kw):
    return B.make_machine(FMEM1, B.FakeBios(**kw), program=images()[which])


@unittest.skipUnless(READY, "falta el programa descifrado (make dc-roms) o la conversión o sh-elf-as (source tools/kos/environ.sh)")
class Layout(unittest.TestCase):
    def test_only_driver_zones_differ_from_megavolt(self):
        a, b = images()["megavolt"], images()["own"]
        conv = B.load_conv()
        zones = {z["addr"]: len(z["dc"]) // 2 for z in conv.load_table()["zones"]}
        allowed = [(int(k, 16), int(k, 16) + zones[k]) for k in O.MEGAVOLT_DRIVER_ZONES] + O.OWN_RANGES
        bad = [hex(B.BASE + i) for i in range(len(a)) if a[i] != b[i] and not any(lo <= B.BASE + i < hi for lo, hi in allowed)]
        self.assertEqual(bad, [], "el driver propio solo debe cambiar las zonas del driver")

    def test_cheat_area_stays_zero(self):
        img = images()["own"]
        self.assertFalse(any(img[0x8C03E560 - B.BASE:0x8C03E677 - B.BASE]), "la capa de cheats necesita 0x8C03E560..0x8C03E676 a cero")

    def test_routines_fit_their_windows(self):
        _, s = O.assemble()
        self.assertLessEqual(s["init_end"], 0x8C03E510)
        self.assertLessEqual(s["reset_end"], 0x8C03E560)
        self.assertLessEqual(s["wrap_end"], s["poll"])
        self.assertLessEqual(s["poll_end"], 0x8C03F218)
        self.assertLessEqual(s["read_end"], 0x8C03F364)

    def test_dead_atomiswave_window_is_unreferenced(self):
        # poll vive en 0x8C03F150..F217, el resto de la función de wrap original; nadie salta ahí desde fuera
        import struct
        aw = FMEM1.read_bytes()[0x100:0x100 + 1189920]
        lo, hi = 0x8C03F150, 0x8C03F218
        for i in range(0, len(aw) - 3, 4):
            self.assertFalse(lo <= struct.unpack_from("<I", aw, i)[0] < hi)


@unittest.skipUnless(READY, "falta el programa descifrado (make dc-roms) o la conversión o sh-elf-as")
class Contract(unittest.TestCase):
    """Lo que ambos drivers deben cumplir."""
    def each(self):
        return ("megavolt", "own")

    def test_read_maps_sectors_and_copies_data(self):
        for which in self.each():
            for off, flag, ln in ((0, 0, 0x800), (0x1000, 0, 0x1800), (0x08000000, 0, 0x800), (0x0E000000, 0, 0x4000),
                                  (0x10000000, 0, 0x800), (0x0FFEF000, 3, 0x3000), (0x4000, 3, 0x800)):
                m = machine(which)
                self.assertEqual(m.call(B.READ, (DEST, flag, off, ln)), 0, (which, off))
                send = [e for e in m.bios.log if e[0] == "send"][0]
                fad, cnt = send[2][0], send[2][1]
                self.assertEqual(send[1], 28)
                self.assertEqual(fad, B.expected_fad(off, flag), (which, hex(off)))
                self.assertEqual(m.read_bytes(DEST, ln), b"".join(B.disc_sector(fad + i) for i in range(cnt))[:ln], (which, hex(off)))
                self.assertEqual(m.rd(0x8C148150, 4), 1)
                self.assertEqual(m.rd(0x8C121E60, 4), ln, "guarda el largo")

    def test_errors(self):
        for which in self.each():
            cases = ((DEST + 4, 0x800, None, 0xFFFFFFFD), (DEST, 0x810, None, 0xFFFFFFFD),
                     (DEST, 0x800, 0x8C148150, 0xFFFFFFFF), (DEST, 0x800, 0x8C148154, 0xFFFFFFFF))
            for dest, ln, setaddr, want in cases:
                m = machine(which)
                if setaddr: m.wr(setaddr, 4, 1)
                self.assertEqual(m.call(B.READ, (dest, 0, 0, ln)) & 0xFFFFFFFF, want, (which, hex(dest), hex(ln), setaddr))
                self.assertFalse([e for e in m.bios.log if e[0] == "send"], "un error no debe enviar nada")

    def test_purge_only_outside_p2_p4(self):
        for which in self.each():
            m = machine(which); m.call(B.READ, (0x8C200000, 0, 0, 0x800)); self.assertEqual(m.purges, [(0x8C200000, 0x800)], which)
            m = machine(which); m.call(B.READ, (0xAC200000, 0, 0, 0x800)); self.assertEqual(m.purges, [], which)

    def test_poll_and_abort_entries(self):
        for which in self.each():
            m = machine(which, dma_polls=2); m.call(B.READ, (DEST, 0, 0, 0x800))
            got = [m.call(0x8C03F374) for _ in range(4)]            # F374 = dma_abort_if_idle del juego -> poll
            self.assertEqual(got[:2], [0, 0], which); self.assertEqual(got[2], 1, which)
            self.assertEqual(m.rd(0x8C148150, 4), 0, "poll limpia la bandera")

    def test_dma_abort_entry_resets_the_drive(self):
        for which in self.each():
            m = machine(which); m.wr(0x8C148150, 4, 1)
            self.assertEqual(m.call(0x8C03F364), 0, which)           # F364 = dma_abort del juego -> reset
            self.assertEqual(m.rd(0x8C148150, 4), 0)
            self.assertIn(("init",), m.bios.log); self.assertEqual([e[1] for e in m.bios.log if e[0] == "send"], [24], which)

    def test_wrap(self):
        for which in self.each():
            m = machine(which); self.assertEqual(m.call(B.WRAP, (DEST, 0x20, 0x20)), 0)
            send = [e for e in m.bios.log if e[0] == "send"][0]
            self.assertEqual(send[2][0], B.expected_fad(0x20 * 64, 0), which)
            m = machine(which); self.assertEqual(m.call(B.WRAP, (DEST, 5, 0)), 0)
            self.assertFalse([e for e in m.bios.log if e[0] == "send"], which)

    def test_init_state_is_identical(self):
        """Tras init, la RAM de estado del módulo y la NVRAM inicial son idénticas entre ambos drivers."""
        out = {}
        for which in self.each():
            m = machine(which)
            self.assertEqual(m.call(B.INIT, (0x2C, 0x8C300000)), 0, which)
            out[which] = (m.read_bytes(0x8C148130, 0x40), m.rd(0x8C121E58, 4), m.read_bytes(0x8C004000, 0x3000),
                          m.read_bytes(0x8C148160, 0x8C0), getattr(m, "registered", None), m.rd(0x8C148150, 4))
            self.assertEqual(m.rd(0x8C148150, 4), 0, "init deja la bandera de DMA a 0 tras esperar la lectura")
        self.assertEqual(out["megavolt"], out["own"])
        st = out["own"][0]
        self.assertEqual(int.from_bytes(st[8:12], "little"), 0x2C); self.assertEqual(int.from_bytes(st[12:16], "little"), 0x8C300000)
        self.assertEqual(int.from_bytes(st[24:28], "little"), 0x8C308000, "tabla de handles = búfer + 0x8000")
        self.assertEqual(out["own"][4], (0x900, 0x8C03E69A, 0x50), "registro del despachador")

    def test_init_returns_minus4_when_the_bios_rejects_the_init_command(self):
        for which in self.each():
            m = machine(which); m.bios.fail.add(24)
            self.assertEqual(m.call(B.INIT, (0x2C, 0x8C300000)) & 0xFFFFFFFF, 0xFFFFFFFC, which)
            self.assertEqual(m.rd(0x8C121E58, 4), 0, "no marca la init como hecha")

    def test_init_argument_checks_and_idempotence(self):
        for which in self.each():
            m = machine(which); self.assertEqual(m.call(B.INIT, (0x2C, 0)) & 0xFFFFFFFF, 0xFFFFFFF6, which)
            m = machine(which); self.assertEqual(m.call(B.INIT, (0x2C, 0x8C300010)) & 0xFFFFFFFF, 0xFFFFFFFD, which)
            m = machine(which); m.call(B.INIT, (0x2C, 0x8C300000)); n = len([e for e in m.bios.log if e[0] == "send"])
            self.assertEqual(m.call(B.INIT, (0x2C, 0x8C300000)), 0)
            self.assertEqual(len([e for e in m.bios.log if e[0] == "send"]), n, "la segunda init no toca el BIOS")


@unittest.skipUnless(READY, "falta el programa descifrado (make dc-roms) o la conversión o sh-elf-as")
class Differences(unittest.TestCase):
    """Diferencias deliberadas del driver propio."""
    def test_reads_exactly_ceil_sectors(self):
        for ln, want in ((0x800, 1), (0x1000, 2), (0x3000, 6), (0x20, 1), (0x820, 2)):
            m = machine("own"); m.call(B.READ, (DEST, 0, 0, ln))
            self.assertEqual([e for e in m.bios.log if e[0] == "send"][0][2][1], want, hex(ln))
            m = machine("megavolt"); m.call(B.READ, (DEST, 0, 0, ln))
            self.assertEqual([e for e in m.bios.log if e[0] == "send"][0][2][1], (ln >> 11) + 1, "la referencia lee uno de más")

    def test_init_reads_six_sectors_of_the_tail(self):
        m = machine("own"); m.call(B.INIT, (0x2C, 0x8C300000))
        dma = [e for e in m.bios.log if e[0] == "dma"][0]
        self.assertEqual((dma[1], dma[2], dma[4]), (0x8C004000, 0x3000, 6))

    def test_bios_failures_return_minus4_instead_of_hanging(self):
        m = machine("own"); m.bios.fail_cmd28 = True
        self.assertEqual(m.call(B.READ, (DEST, 0, 0, 0x800)) & 0xFFFFFFFF, 0xFFFFFFFC)
        self.assertEqual(m.rd(0x8C148150, 4), 0, "no deja el DMA marcado como activo")

    def test_wrap_masks_record_to_16_bits(self):
        m = machine("own"); m.call(B.WRAP, (DEST, 0x10020, 0x20))
        self.assertEqual([e for e in m.bios.log if e[0] == "send"][0][2][0], B.expected_fad(0x20 * 64, 0))

    def test_never_touches_r6_semantics_like_reference(self):
        # misma entrada del BIOS que la referencia: vector 0x8C0000C0 y r7 = función
        for which in ("megavolt", "own"):
            m = machine(which); m.call(B.READ, (DEST, 0, 0, 0x800))
            self.assertEqual([e[0] for e in m.bios.log][:1], ["send"], which)


@unittest.skipUnless(READY, "falta el programa descifrado (make dc-roms) o la conversión o sh-elf-as")
class IntroToggle(unittest.TestCase):
    """Redirección de un rango de FAD a otra copia del disco (toggle de la música). El rango cubre los bancos 2 y 3 de la zona virtual."""
    A_LO, A_HI = 0x12004000, 0x18040000                    # direcciones AW del primer y del último+1 byte del rango (cruza el hueco del banco 3)
    LO = B.expected_fad(A_LO - 0x11000, 3)
    HI = B.expected_fad(A_HI - 0x11000, 3)
    D1, D2 = 0x00040000, 0x00080000

    def mk(self, sel):
        m = machine("own")
        base = O.INTRO_BLK
        self.assertEqual(m.rd(base, 4), 0x52544E49, "el bloque tiene su magic")
        for i, v in enumerate((sel, self.LO, self.HI, self.D1, self.D2)):
            m.wr(base + 4 + 4 * i, 4, v)
        return m

    def fad(self, m, off, ln=0x800, flag=3):
        """`off` = dirección absoluta de la ROM; con flag != 0 el juego pasa el offset relativo al record 3 (menos 0x11000)."""
        r6 = off - 0x11000 if flag else off
        self.assertEqual(m.call(B.READ, (DEST, flag, r6, ln)), 0)
        send = [e for e in m.bios.log if e[0] == "send"][0]
        return send[2][0], send[2][1], m

    def normal(self, off, flag=3):
        return B.expected_fad(off - 0x11000 if flag else off, flag)

    def test_sel0_is_untouched(self):
        for off in (self.A_LO, self.A_LO + 0x1000, 0x18020000, self.A_HI - 0x800):
            f, _, _ = self.fad(self.mk(0), off)
            self.assertEqual(f, self.normal(off), hex(off))

    def test_copies_add_the_delta(self):
        for sel, d in ((1, self.D1), (2, self.D2)):
            for off in (self.A_LO, self.A_LO + 0x800, self.A_LO + 0x7F800, 0x15FFF800, 0x18011000, 0x18020000, self.A_HI - 0x800):
                f, cnt, m = self.fad(self.mk(sel), off)
                self.assertEqual(f, self.normal(off) + d, (sel, hex(off)))
                self.assertEqual(m.read_bytes(DEST, 0x800), B.disc_sector(f))

    def test_multi_sector_read_inside_the_range(self):
        f, cnt, m = self.fad(self.mk(1), self.A_LO + 0x1000, 0x4000)
        self.assertEqual((f, cnt), (self.normal(self.A_LO + 0x1000) + self.D1, 8))
        self.assertEqual(m.read_bytes(DEST, 0x4000), b"".join(B.disc_sector(f + i) for i in range(8)))

    def test_outside_the_range_is_untouched(self):
        for sel in (1, 2):
            for off in (self.A_LO - 0x800, self.A_HI, self.A_HI + 0x800, 0x11000, 0x08505800, 0x10000000 + 0x11000):
                for flag in (0, 3):
                    f, _, _ = self.fad(self.mk(sel), off, flag=flag)
                    self.assertEqual(f, self.normal(off, flag), (sel, flag, hex(off)))

    def test_flag_makes_no_difference_to_the_target(self):
        for off in (self.A_LO, self.A_LO + 0x800, 0x18020000):
            f0, _, _ = self.fad(self.mk(1), off, flag=0)
            f3, _, _ = self.fad(self.mk(1), off, flag=3)
            self.assertEqual(f0, f3, hex(off))

    def test_fourth_bank_hole(self):
        # un archivo de la zona virtual en el banco 3 (AW 0x18000000 = F 0x12000000 = primer sector tras 3 bancos de 96 MiB)
        self.assertEqual(self.normal(0x18011000, 0), 0xB18A + (0x12011000 >> 11))
        f, _, _ = self.fad(self.mk(0), 0x18011000, flag=3)
        self.assertEqual(f, 0xB18A + (0x12011000 >> 11))

    def test_errors_still_checked_before_redirect(self):
        m = self.mk(1)
        self.assertEqual(m.call(B.READ, (DEST + 4, 0, self.A_LO, 0x800)) & 0xFFFFFFFF, 0xFFFFFFFD)
        self.assertFalse([e for e in m.bios.log if e[0] == "send"])


if __name__ == "__main__":
    unittest.main()
