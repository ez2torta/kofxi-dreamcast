"""Pruebas de gdi-from-rom. Las que necesitan las ROM (decrypted/ o roms/) se omiten si faltan.

  python3 -I dreamcast/gdi-from-rom/test_gdi_from_rom.py
"""
import hashlib, importlib.util, json, lzma, sys, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / (name + ".py"))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


conv = load("dc_conversion")
FMEM_DEC = ROOT / "build" / "gdi-from-rom" / "cache" / "ax3201p01.fmem1.dec"
HAVE_TABLE = conv.TABLE.exists()
ROMS = ROOT / "roms"
T = json.loads((HERE / "templates.json").read_text())
HAVE_TEMPLATES = all((HERE / "templates" / (n + ".xz")).exists() for n in T["files"])


@unittest.skipUnless(HAVE_TABLE, "falta dc_conversion.json (make dc-conversion)")
class Conversion(unittest.TestCase):
    def test_table_shape(self):
        t = conv.load_table()
        self.assertEqual(t["payload"], 1189920)
        self.assertTrue(all(len(z["aw"]) == len(z["dc"]) for z in t["zones"]))
        addrs = [int(z["addr"], 16) for z in t["zones"]]
        self.assertEqual(addrs, sorted(addrs))
        for z, nz in zip(t["zones"], addrs[1:]):          # sin solapes
            self.assertLessEqual(int(z["addr"], 16) + len(z["aw"]) // 2, nz)

    @unittest.skipUnless(FMEM_DEC.exists(), "falta el programa descifrado (make dc-roms) o la conversión")
    def test_reproduces_reference_track04(self):
        img = conv.build_track04(FMEM_DEC.read_bytes())
        self.assertEqual(hashlib.sha256(img).hexdigest(), conv.load_table()["track04_sha256"])
        self.assertEqual(len(img), conv.TRACK04_LEN)

    @unittest.skipUnless(FMEM_DEC.exists(), "falta el programa descifrado (make dc-roms) o la conversión")
    def test_accepts_hacked_rom_and_preserves_changes(self):
        fm = bytearray(FMEM_DEC.read_bytes())
        fm[0x200] ^= 1                                     # cambio de un hack fuera de las zonas de conversión
        img = conv.build_track04(bytes(fm))
        ref = conv.build_track04(FMEM_DEC.read_bytes())
        self.assertEqual(len(img), conv.TRACK04_LEN)
        diff = [i for i in range(len(img)) if img[i] != ref[i]]
        self.assertEqual(diff, [0x200 - conv.FMEM_SKIP])

    @unittest.skipUnless(FMEM_DEC.exists(), "falta el programa descifrado (make dc-roms) o la conversión")
    def test_accepts_zone_already_patched_like_madgear(self):
        t = conv.load_table()
        z = next(z for z in t["zones"] if z["aw"] != z["dc"])
        o = int(z["addr"], 16) - conv.LOAD_BASE + conv.FMEM_SKIP
        fm = bytearray(FMEM_DEC.read_bytes())
        dc = bytes.fromhex(z["dc"])
        fm[o:o + len(dc)] = dc
        img = conv.build_track04(bytes(fm))
        self.assertEqual(hashlib.sha256(img).hexdigest(), t["track04_sha256"])

    @unittest.skipUnless(FMEM_DEC.exists(), "falta el programa descifrado (make dc-roms) o la conversión")
    def test_rejects_bad_hack_without_writing(self):
        # cabecera que no es de KOF XI
        fm = bytearray(FMEM_DEC.read_bytes()); fm[0] ^= 1
        with self.assertRaises(ValueError):
            conv.build_track04(bytes(fm))
        # primera zona con bytes que no son AW ni el resultado DC
        t = conv.load_table()
        z = t["zones"][0]
        o = int(z["addr"], 16) - conv.LOAD_BASE + conv.FMEM_SKIP
        fm = bytearray(FMEM_DEC.read_bytes()); fm[o] ^= 1
        with self.assertRaises(ValueError):
            conv.build_track04(bytes(fm))
        # misma ROM pero con SHA falsificado a propósito: la zona sigue rechazándose
        t2 = dict(t); t2["fmem1_dec_sha256"] = conv.sha(fm)
        with self.assertRaises(ValueError):
            conv.build_track04(bytes(fm), t2)
        # hack que rompe la cabecera de arranque que verifica el loader
        fm = bytearray(FMEM_DEC.read_bytes()); fm[conv.FMEM_SKIP] ^= 1
        with self.assertRaises(ValueError):
            conv.build_track04(bytes(fm))


class Templates(unittest.TestCase):
    @unittest.skipUnless(HAVE_TEMPLATES, "faltan las plantillas (make dc-templates)")
    def test_templates_match_manifest(self):
        for name, want in T["files"].items():
            data = lzma.decompress((HERE / "templates" / (name + ".xz")).read_bytes())
            self.assertEqual((len(data), hashlib.sha256(data).hexdigest()), (want["len"], want["sha256"]), name)

    @unittest.skipUnless(HAVE_TEMPLATES, "faltan las plantillas (make dc-templates)")
    def test_volume_rename_same_length(self):
        head = lzma.decompress((HERE / "templates" / "track03_head.bin.xz").read_bytes())
        donor = T["donor_volume"].encode()
        n = head.count(donor)
        self.assertGreaterEqual(n, 2)
        new = head.replace(donor, b"KOF XI".ljust(len(donor)))
        self.assertEqual(len(new), len(head))
        self.assertEqual(new.count(donor), 0)

    def test_gdi_text(self):
        self.assertIn("track04.iso", T["gdi"])
        self.assertEqual(T["gdi"].split()[0], "4")


@unittest.skipUnless(ROMS.exists() and (ROOT / "build/gdi-from-rom/cache").exists() and HAVE_TABLE and HAVE_TEMPLATES,
                     "faltan roms/, la caché de descifrado, la conversión o las plantillas")
class Assemble(unittest.TestCase):
    def test_donor_volume_build_equals_reference(self):
        import shutil, tempfile
        asm = load("assemble")
        d = Path(tempfile.mkdtemp()) / "base"
        asm.build(ROMS, d, ROOT / "build/gdi-from-rom/cache", None, log=lambda *_: None)
        h = hashlib.sha256()
        with open(d / "track03.iso", "rb") as f:
            for c in iter(lambda: f.read(1 << 20), b""):
                h.update(c)
        self.assertEqual(h.hexdigest(), T["track03_donor_sha256"])
        for name in ("track01.iso", "track02.raw"):
            self.assertEqual(hashlib.sha256((d / name).read_bytes()).hexdigest(), T["files"][name]["sha256"])
        shutil.rmtree(d.parent)


if __name__ == "__main__":
    unittest.main()
