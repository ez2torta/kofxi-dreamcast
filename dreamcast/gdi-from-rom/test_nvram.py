#!/usr/bin/env python3
"""nvram.py: free play, idioma y botones cambian solo sus bytes y sus CRC, en las dos copias; el resto queda igual que la base."""
import importlib.util, struct, unittest, zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sp = importlib.util.spec_from_file_location("nvram", HERE / "nvram.py"); N = importlib.util.module_from_spec(sp); sp.loader.exec_module(N)


def crc_ok(b, s, size, off):
    r = bytearray(b[s:s + size]); w = struct.unpack_from("<I", r, off)[0]; r[off:off + 4] = bytes(4)
    return w == zlib.crc32(bytes(r))


class T(unittest.TestCase):
    def test_options(self):
        base = N.BASE.read_bytes()
        for lang, code in N.LANGS.items():
            for fp in (True, False):
                b = N.build(lang, fp)
                self.assertEqual(len(b), N.SIZE)
                for s in (0x120, 0x148):
                    self.assertEqual(b[s], int(fp)); self.assertTrue(crc_ok(b, s, 0x28, 0x14))
                for s in (0x240, 0x260):
                    self.assertEqual(b[s + 2], code); self.assertTrue(crc_ok(b, s, 0x20, 0x08))
                changed = {i for i in range(len(base)) if b[i] != base[i]}
                allowed = {s + k for s in (0x120, 0x148) for k in (0, 0x14, 0x15, 0x16, 0x17)} | \
                          {s + k for s in (0x240, 0x260) for k in (2, 8, 9, 10, 11)}
                allowed |= {o + k for o in N.BUTTONS_OFFS for k in range(len(N.BUTTONS))}
                allowed |= {0x80 + k for k in [*range(0x1C, 0x24), *range(0x44, 0x48)]}   # CRC del id 2 y de la cabecera activa
                self.assertLessEqual(changed, allowed)
                self.check_buttons(b)
                self.assertFalse(any(b[len(base):]))

    def check_buttons(self, b):
        """Lo que hace el juego (0x8C0F4410): cabecera con magia y CRC válidos, id 2 activo, y la copia leída con su CRC."""
        active = []
        for h in N.HEADERS:
            self.assertTrue(N._header_ok(b, h))
            if b[h + 5 + N.BUTTONS_ID]:
                active.append(h)
                for k, o in enumerate(N.BUTTONS_OFFS):
                    self.assertEqual(b[o:o + 10], N.BUTTONS)
                    self.assertEqual(struct.unpack_from("<I", b, h + 0x0C + 8 * N.BUTTONS_ID + 4 * k)[0], zlib.crc32(b[o:o + 10]))
        self.assertEqual(active, [0x80])
        self.assertGreater(b[0x80 + 0x48], b[0x20 + 0x48])   # la de 0x80 es la más nueva
        self.assertEqual(struct.unpack("<5H", N.BUTTONS), (3, 0, 4, 1, 2))

    def test_base_is_spanish_without_freeplay(self):
        b, base = bytearray(N.build("es", False)), N.BASE.read_bytes()
        self.assertEqual(base[0x2038:0x204C], bytes.fromhex("0000030001000400020000000300010004000200"))  # fábrica
        b[0x2038:0x204C] = base[0x2038:0x204C]
        b[0x80:0xE0] = base[0x80:0xE0]
        self.assertEqual(bytes(b[:len(base)]), base)

    def test_megavolt_nvram_uses_the_same_buttons(self):
        """En la cola del disco de megavolt (si está), la cabecera válida más nueva apunta a 3,0,4,1,2 en la copia 1."""
        tail = HERE / "templates" / "track03_tail.bin.xz"
        if not tail.exists():
            self.skipTest("sin la cola de referencia")
        import lzma
        m = lzma.decompress(tail.read_bytes())
        h = max((h for h in N.HEADERS if N._header_ok(m, h)), key=lambda h: m[h + 0x48])
        self.assertEqual(struct.unpack_from("<I", m, h + 0x0C + 8 * N.BUTTONS_ID)[0], zlib.crc32(m[0x2038:0x2042]))
        self.assertEqual(m[0x2038:0x2042], N.BUTTONS)

    def test_ngbc(self):
        """Solo cambian GAME MODE, BUTTON SETTINGS (0,3,1,4,2, medido en el juego) y sus CRC."""
        base = N.NGBC_BASE.read_bytes()
        self.assertEqual(base[0x202E:0x2038], bytes.fromhex("00000100030004000200"))      # la copia que el juego cargaba: 0,1,3,4,2
        off, on = N.build("en", False, "ngbc"), N.build("en", True, "ngbc")
        for b in (off, on):
            for h in N.HEADERS:
                self.assertTrue(N._header_ok(b, h, N.NGBC_HEADER_MAGIC))
                for k, o in enumerate(N.NGBC_BUTTONS_OFFS):
                    self.assertEqual(b[o:o + 10], N.NGBC_BUTTONS)
                    self.assertEqual(struct.unpack_from("<I", b, h + 0x0C + 8 * N.BUTTONS_ID + 4 * k)[0], zlib.crc32(b[o:o + 10]))
        self.assertEqual(struct.unpack("<5H", N.NGBC_BUTTONS), (0, 3, 1, 4, 2))
        allowed = {o + k for o in N.NGBC_BUTTONS_OFFS for k in range(10)}
        allowed |= {h + k for h in N.HEADERS for k in [*range(0x1C, 0x24), *range(0x44, 0x48)]}
        self.assertLessEqual({i for i in range(len(base)) if off[i] != base[i]}, allowed)
        self.assertEqual(len(on), N.SIZE)
        for s in (0x120, 0x148):
            self.assertEqual(on[s], 1); self.assertTrue(crc_ok(on, s, 0x28, 0x14))
        allowed = {s + k for s in (0x120, 0x148) for k in (0, 0x14, 0x15, 0x16, 0x17)}
        self.assertLessEqual({i for i in range(len(on)) if on[i] != off[i]}, allowed)
        with self.assertRaises(SystemExit):
            N.build("es", True, "ngbc")


if __name__ == "__main__":
    unittest.main()
