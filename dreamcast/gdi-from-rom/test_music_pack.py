#!/usr/bin/env python3
"""Pruebas de music_pack.py y de la conversión ADX PS2 -> arcade (sin ROM ni AFS: datos sintéticos)."""
import math, shutil, struct, sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import importlib.util
def load(n):
    sp = importlib.util.spec_from_file_location(n, Path(__file__).with_name(n + ".py")); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
MP, SW = load("music_pack"), load("audio_swap")


def adx_v4(ns=64 * 32, off=0x800 + 0x38, loop=None, ch=2, sr=48000):
    """ADX v4 sintético con cabecera de `off` bytes (con bloque de loop si `loop` = (inicio, fin) en muestras)."""
    block = 18 * ch
    nb = -(-ns // 32)
    h = bytearray(off)
    h[0:2] = b"\x80\x00"; h[2:4] = struct.pack(">H", off - 4); h[4:8] = bytes([3, 18, 4, ch]); h[8:12] = struct.pack(">I", sr); h[12:16] = struct.pack(">I", ns)
    h[0x10:0x12] = b"\x01\xf4"; h[0x12] = 4; h[0x13] = 0
    h[0x14:0x20] = bytes([0, 0, 0, 0, 0xff, 0xfe, 0xff, 0xfe, 0xff, 0xfa, 0xff, 0xfa])        # historial del decodificador (v4)
    h[off - 6:off] = b"(c)CRI"
    if loop:
        ss, es = loop
        sb = off + ss // 32 * block
        eb = off + -(-es // 32) * block
        h[0x20:0x38] = struct.pack(">HHIIIII", 0x1b, 1, 1, ss, sb, es, eb)[0:4] + struct.pack(">IIIII", 1, ss, sb, es, eb)[0:20]
    data = bytes((i * 7) & 0xFF for i in range(nb * block))
    stop = b"\x80\x01\x00\x0e" + bytes(14)
    return bytes(h) + data + stop + bytes(0x100)


class Convert(unittest.TestCase):
    def test_loop_block_moves_and_header_size_is_kept(self):
        b = adx_v4(loop=(64 * 8, 64 * 30))
        o = SW.adx_ps2_to_arcade(b)
        off = SW.adx_info(b)["off"]
        self.assertEqual(SW.adx_info(o)["off"], off)
        self.assertEqual(o[0x12], 3)
        self.assertEqual(o[0x14:0x2C], b[0x20:0x38])
        self.assertEqual(o[0x2C:0x38], bytes(12))
        self.assertEqual(o[off:off + 100], b[off:off + 100])
        self.assertTrue(o.endswith(b"\x80\x01\x00\x0e" + bytes(14)))     # el relleno del AFS se recorta tras el cierre
        en, ss, sb, es, eb = struct.unpack_from(">IIIII", o, 0x18)
        self.assertEqual((en, ss), (1, 512))
        self.assertEqual(sb, off + 512 // 32 * 36)

    def test_minimal_header_has_no_loop(self):
        b = adx_v4(off=0x28)
        o = SW.adx_ps2_to_arcade(b)
        self.assertEqual((SW.adx_info(o)["off"], o[0x12]), (0x24, 3))
        self.assertEqual(o[0x14:0x1E], bytes(10))

    def test_bad_loop_is_rejected(self):
        b = bytearray(adx_v4(loop=(64 * 8, 64 * 30)))
        struct.pack_into(">I", b, 0x2C, 12345)                            # byte de inicio que no corresponde a la muestra
        with self.assertRaises(ValueError):
            SW.adx_ps2_to_arcade(bytes(b))

    def test_missing_stop_is_rejected(self):
        b = adx_v4(loop=(64 * 8, 64 * 30))
        off = SW.adx_info(b)["off"]
        end = off + 64 * 36
        with self.assertRaises(ValueError):
            SW.adx_ps2_to_arcade(b[:end] + bytes(0x40))


class Place(unittest.TestCase):
    def test_sequential_and_bank_rules(self):
        sizes = {"a": 0x100000, "b": 0x200000}
        pos, end, skipped = MP.place(sizes, ["a", "b"])
        self.assertEqual((pos["a"], pos["b"], end, skipped), (MP.F0, MP.F0 + 0x100000, MP.F0 + 0x300000, []))

    def test_file_never_crosses_the_bank_change(self):
        near = MP.BANK3 - MP.F0 - 0x80000
        pos, end, _ = MP.place({"a": near, "b": 0x100000}, ["a", "b"])
        self.assertEqual(pos["b"], MP.BANK3_FIRST)
        self.assertEqual(end, MP.BANK3_FIRST + 0x100000)

    def test_bank3_start_is_reserved(self):
        pos, _, _ = MP.place({"a": MP.BANK3 - MP.F0, "b": 0x1000}, ["a", "b"])       # a termina justo en el banco 3
        self.assertEqual(pos["b"], MP.BANK3_FIRST)

    def test_overflow_skips_but_continues_with_smaller_ones(self):
        big = MP.F_END - MP.BANK3_FIRST
        pos, _, skipped = MP.place({"a": MP.BANK3 - MP.F0, "b": big + 0x800, "c": 0x1000}, ["a", "b", "c"])
        self.assertEqual(skipped, ["b"])
        self.assertEqual(pos["c"], MP.BANK3_FIRST)

    def test_everything_sector_aligned(self):
        pos, _, _ = MP.place({"a": 0x800, "b": 0x1800}, ["a", "b"])
        self.assertTrue(all(v % 0x800 == 0 for v in pos.values()))


class Records(unittest.TestCase):
    def test_patch_records_in_the_three_tables(self):
        roms = load("roms")
        m1, m4, m7 = roms.MROMS[0], roms.MROMS[3], roms.MROMS[6]
        dec = {m: bytearray(0x1000) for m in roms.MROMS}
        for m in (m1, m4, m7):
            dec[m][5 * 64 + 16:5 * 64 + 26] = b"ADX0001.AD"[:10]
        dec[m1][5 * 64 + 16:5 * 64 + 27] = b"ADX0001.ADX"
        dec[m4][5 * 64 + 16:5 * 64 + 27] = b"ADX0001.ADX"
        dec[m7][5 * 64 + 16:5 * 64 + 27] = b"ADX0001.ADX"
        man = {"tracks": [{"name": "ADX0001.ADX", "index": 5, "F": 0x12011000, "S": 0x4000}]}
        out = MP.patch_records({k: bytes(v) for k, v in dec.items()}, man)
        self.assertEqual(struct.unpack_from("<II", out[m1], 5 * 64 + 8), (0x12011000, 0x4000))
        self.assertEqual(struct.unpack_from("<II", out[m4], 5 * 64 + 8), (0x12011000 - 0xC000000, 0x4000))
        self.assertEqual(struct.unpack_from("<II", out[m7], 5 * 64 + 8), (0x12011000 - 0xC000000, 0x4000))
        bad = {"tracks": [{"name": "OTRO.ADX", "index": 5, "F": 0x12011000, "S": 0x4000}]}
        with self.assertRaises(ValueError):
            MP.patch_records({k: bytes(v) for k, v in dec.items()}, bad)


def adx_ps2_with_audio(ns48, loop=None, off=None):
    """ADX v4 de 48 kHz estéreo con audio real (dos senos), codificado por ffmpeg y con la cabecera de PS2."""
    pcm = b"".join(struct.pack("<hh", int(9000 * math.sin(2 * math.pi * 440 * n / 48000)), int(7000 * math.sin(2 * math.pi * 997 * n / 48000))) for n in range(ns48))
    enc = SW._ffmpeg(["-f", "s16le", "-ar", "48000", "-ac", "2", "-i", "pipe:0", "-c:a", "adpcm_adx", "-f", "adx", "pipe:1"], pcm)
    data = enc[SW.adx_info(enc)["off"]:][:-(-ns48 // 32) * 36]
    h = bytearray(adx_v4(ns=ns48, off=off or (0x800 + 0x38 if loop else 0x28), loop=loop))
    n = SW.adx_info(bytes(h))["off"]
    return bytes(h[:n]) + data + b"\x80\x01\x00\x0e" + bytes(14)


@unittest.skipUnless(shutil.which("ffmpeg"), "falta ffmpeg")
class Resample(unittest.TestCase):
    def snr(self, a, b, skip):
        x = struct.unpack("<%dh" % (len(a) // 2), a); y = struct.unpack("<%dh" % (len(b) // 2), b)
        x, y = x[skip:-skip], y[skip:-skip]
        return 10 * math.log10(sum(v * v for v in x) / max(1, sum((v - w) ** 2 for v, w in zip(x, y))))

    def check(self, ns48, loop):
        src = adx_ps2_with_audio(ns48, loop)
        out = SW.adx_resample(src, 24000)
        i = SW.adx_info(out)
        self.assertEqual((i["sr"], i["ch"], i["ver"]), (24000, 2, 3))
        end = i["off"] + -(-i["ns"] // 32) * 36
        self.assertEqual(out[end:], b"\x80\x01\x00\x0e" + bytes(14))
        return src, out, i

    def test_without_loop(self):
        src, out, i = self.check(48000, None)
        self.assertEqual((i["ns"], i["off"], SW.adx_loop(out)), (24000, 0x24, None))
        self.assertLess(len(out), len(src) * 0.52)
        want = SW.pcm_resample(SW.adx_pcm(SW.adx_ps2_to_arcade(src)), 2, 48000, 24000)
        self.assertGreater(self.snr(want[:24000 * 4], SW.adx_pcm(out), 400), 20.0)      # audio reconocible tras la segunda compresión

    def test_loop_points_are_halved_and_aligned(self):
        for start in (64 * 100, 64 * 100 + 32, 32 * 5):                 # inicios que caen en bloque entero y a medio bloque a 24 kHz
            src, out, i = self.check(48000, (start, 46001))
            ss, es = SW.adx_loop(out)
            pad = i["ns"] - 24000
            self.assertEqual(ss % 32, 0)
            self.assertEqual((ss, es), (start // 2 + pad, 46001 // 2 + pad))
            self.assertIn(pad, (0, 16))
            en, ss_, sb, es_, eb = struct.unpack_from(">IIIII", out, 0x18)
            self.assertEqual(sb % 0x800, 0, "byte de inicio alineado a sector")
            self.assertEqual((sb, eb), (i["off"] + ss // 32 * 36, i["off"] + -(-es // 32) * 36))
            self.assertEqual(out[i["off"] - 6:i["off"]], b"(c)CRI")

    def test_encoder_follows_the_decoder_state_with_full_scale_signal(self):
        # onda cuadrada a fondo de escala: si el estado del codificador no satura como el decodificador, aparecen errores enormes
        pcm = b"".join(struct.pack("<hh", 32767 if (n // 24) % 2 else -32768, 32767 if (n // 7) % 2 else -32768) for n in range(32 * 400))
        data = SW.adx_encode(pcm, 2, 24000)
        hdr = bytearray(b"\x80\x00\x00\x20\x03\x12\x04\x02") + struct.pack(">II", 24000, 32 * 400) + b"\x01\xf4\x03\x00" + bytes(10) + b"(c)CRI"
        got = SW.adx_pcm(bytes(hdr) + data + b"\x80\x01\x00\x0e" + bytes(14))
        x = struct.unpack("<%dh" % (len(pcm) // 2), pcm); y = struct.unpack("<%dh" % (len(got) // 2), got)
        self.assertGreater(10 * math.log10(sum(v * v for v in x) / max(1, sum((v - w) ** 2 for v, w in zip(x, y)))), 8.0)
        self.assertLessEqual(max(int.from_bytes(data[i:i + 2], "big") for i in range(0, len(data), 18)), SW.ADX_MAX_SCALE - 1)
        c0, c1 = SW.adx_coefs(24000)                            # decodificador de referencia (multiplicador = guardado + 1)
        for ch in (0, 1):
            s1 = s2 = 0; dec = []
            for f in range(400):
                blk = data[f * 36 + ch * 18:f * 36 + ch * 18 + 18]
                scale = int.from_bytes(blk[:2], "big") + 1
                for n in range(32):
                    d = (blk[2 + n // 2] >> (0 if n % 2 else 4)) & 15
                    r = (d - 16 if d > 7 else d) * scale + ((c0 * s1 + c1 * s2) >> 12)
                    s2, s1 = s1, max(-32768, min(32767, r))
                    dec.append(s1)
            ref = x[ch::2]
            self.assertGreater(10 * math.log10(sum(v * v for v in ref) / max(1, sum((v - w) ** 2 for v, w in zip(ref, dec)))), 8.0)

    def test_encoder_block_layout(self):
        data = SW.adx_encode(bytes(32 * 2 * 2 * 3), 2, 24000)
        self.assertEqual(len(data), 3 * 36)
        self.assertEqual(data[:18], bytes(18))                  # silencio: valor guardado 0 (multiplicador 1)
        with self.assertRaises(ValueError):
            SW.adx_encode(bytes(100), 2, 24000)

    def test_non_integer_ratio_is_rejected(self):
        with self.assertRaises(ValueError):
            SW.adx_resample(adx_ps2_with_audio(4800), 32000)


class Process(unittest.TestCase):
    def test_spec_parsing(self):
        self.assertIsNone(SW.make_process("none"))
        self.assertIsNone(SW.make_process(None))
        self.assertTrue(callable(SW.make_process("gain:3")))
        self.assertTrue(callable(SW.make_process("comp")))
        with self.assertRaises(ValueError):
            SW.make_process("limitador")

    @unittest.skipUnless(shutil.which("ffmpeg"), "falta ffmpeg")
    def test_gain_is_applied_before_encoding(self):
        pcm = b"".join(struct.pack("<hh", 1000, -1000) for _ in range(48000))
        out = SW.make_process("gain:6")(pcm, 2, 24000)
        x = struct.unpack("<%dh" % (len(out) // 2), out)
        self.assertAlmostEqual(sum(abs(v) for v in x[::2]) / len(x[::2]) / 1000, 10 ** (6 / 20), delta=0.02)


class Scope(unittest.TestCase):
    def test_endings_are_out_and_staff_roll_is_in(self):
        self.assertEqual(MP.EXCLUDED, ("ADX0155", "ADX0156", "ADX0157", "ADX0158", "ADX0159", "ADX015A", "ADX015B", "ADX015C", "ADX015D"))
        self.assertNotIn("ADX015E", MP.EXCLUDED)
        self.assertEqual((MP.VARIANTS, MP.ARRANGE_RATE), (("arcade", "arrange"), 24000))


if __name__ == "__main__":
    unittest.main()
