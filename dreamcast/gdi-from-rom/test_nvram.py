#!/usr/bin/env python3
"""nvram.py: free play e idioma cambian solo sus bytes y sus CRC, en las dos copias; el resto queda igual que la base."""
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
                allowed |= set(range(N.BUTTONS_OFF, N.BUTTONS_OFF + len(N.BUTTONS)))
                self.assertLessEqual(changed, allowed)
                self.assertEqual(b[N.BUTTONS_OFF:N.BUTTONS_OFF + 20], N.BUTTONS)
                self.assertFalse(any(b[len(base):]))

    def test_base_is_spanish_without_freeplay(self):
        b, base = bytearray(N.build("es", False)), N.BASE.read_bytes()
        self.assertEqual(base[N.BUTTONS_OFF:N.BUTTONS_OFF + 20], bytes.fromhex("0000030001000400020000000300010004000200"))  # fábrica
        b[N.BUTTONS_OFF:N.BUTTONS_OFF + 20] = base[N.BUTTONS_OFF:N.BUTTONS_OFF + 20]
        self.assertEqual(bytes(b[:len(base)]), base)


if __name__ == "__main__":
    unittest.main()
