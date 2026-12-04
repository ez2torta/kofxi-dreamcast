#!/usr/bin/env python3
"""dc_conversion.S debe reensamblar a los mismos bytes que dc_conversion.json (28 zonas). Necesita sh-elf-as (KOS)."""
import json, shutil, subprocess, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = 0x8C010000
HAVE_JSON = (HERE / "dc_conversion.json").exists()


class AsmMatchesJson(unittest.TestCase):
    @unittest.skipUnless(shutil.which("sh-elf-as") and shutil.which("sh-elf-objcopy"), "sin sh-elf-as (source tools/kos/environ.sh)")
    def test_zones_identical(self):
        if not (HAVE_JSON and (HERE / "dc_conversion.S").exists()):
            self.skipTest("falta dc_conversion.json o dc_conversion.S ")
        zones = json.loads((HERE / "dc_conversion.json").read_text())["zones"]
        with tempfile.TemporaryDirectory() as d:
            o, b = Path(d) / "z.o", Path(d) / "z.bin"
            subprocess.check_call(["sh-elf-as", "-little", "-isa=sh4", "-o", str(o), str(HERE / "dc_conversion.S")])
            subprocess.check_call(["sh-elf-objcopy", "-O", "binary", str(o), str(b)])
            img = b.read_bytes()
        for z in zones:
            off = int(z["addr"], 16) - BASE
            dc = bytes.fromhex(z["dc"])
            self.assertEqual(img[off:off + len(dc)], dc, z["addr"])

    def test_every_zone_has_a_note(self):
        if not (HAVE_JSON and (HERE / "zone_notes.json").exists()):
            self.skipTest("falta dc_conversion.json o zone_notes.json")
        notes = json.loads((HERE / "zone_notes.json").read_text())
        for z in json.loads((HERE / "dc_conversion.json").read_text())["zones"]:
            self.assertIn(z["addr"], notes)


if __name__ == "__main__":
    unittest.main()
