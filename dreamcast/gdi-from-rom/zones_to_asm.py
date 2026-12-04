#!/usr/bin/env python3
"""Genera dc_conversion.S (ensamblador SH-4) a partir de dc_conversion.json.

Herramienta de una sola vez: desensambla cada zona de la conversión AW->DC (bytes DC), reconstruye etiquetas y lo emite como código
ensamblable. La prueba (test_dc_conversion_asm.py) reensambla el .S y exige que cada zona salga **idéntica** a los bytes del JSON; las
anotaciones que explican qué hace cada zona se añaden a mano sobre el .S generado (ver ANNOTATIONS en este archivo).

  source tools/kos/environ.sh
  python3 -I zones_to_asm.py --out dc_conversion.S
"""
import argparse, json, re, subprocess, struct, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = 0x8C010000
ANNOT = HERE / "zone_notes.json"      # {"0x8C03E412": "texto", ...}: comentarios a mano, se conservan al regenerar


def disasm(blob, addr):
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "z.bin"
        p.write_bytes(blob)
        out = subprocess.check_output(["sh-elf-objdump", "-D", "-b", "binary", "-m", "sh4", "-EL",
                                       "--adjust-vma=%#x" % addr, str(p)], text=True)
    res = {}
    for ln in out.splitlines():
        m = re.match(r"\s*([0-9a-f]+):\t([0-9a-f ]+?)\s*\t(.*)", ln)
        if m:
            res[int(m.group(1), 16)] = m.group(3).strip()
    return res


def zone_asm(addr, dc, notes, img=None, extra_data4=()):
    """Líneas de ensamblador para una zona. Con `img` (imagen DC) se extiende a direcciones pares con los bytes contiguos, que son
    idénticos en AW y DC; si no se puede, se emiten .byte."""
    L = []
    if img is not None and (addr & 1 or len(dc) & 1):
        a0 = addr & ~1
        a1 = (addr + len(dc) + 1) & ~1
        dc = img[a0 - BASE:a1 - BASE]
        addr = a0
    end = addr + len(dc)
    if addr & 1 or len(dc) & 1:
        L.append("\t.byte " + ",".join("0x%02x" % b for b in dc))
        return L
    ins = disasm(dc, addr)
    data4_hint = {t for t in extra_data4 if addr <= t and t + 4 <= addr + len(dc)}
    words = {addr + i: struct.unpack_from("<H", dc, i)[0] for i in range(0, len(dc), 2)}
    # 1) datos: destinos de cargas PC-relativas (.l = 4 B, .w = 2 B) dentro de la zona
    data4, data2 = set(), set()
    for a, w in words.items():
        if w >> 12 == 0xD:
            t = ((a + 4) & ~3) + (w & 0xFF) * 4
            if addr <= t and t + 4 <= end:
                data4.add(t)
        elif w >> 12 == 0x9:
            t = a + 4 + (w & 0xFF) * 2
            if addr <= t and t + 2 <= end:
                data2.add(t)
        elif w >> 8 == 0xC7:
            t = ((a + 4) & ~3) + (w & 0xFF) * 4
            if addr <= t and t + 4 <= end:
                data4.add(t)
    data4 |= data4_hint
    # 2) etiquetas: destinos de saltos y de cargas dentro de la zona
    labels = set(data4) | set(data2)
    for a, w in words.items():
        top = w >> 12
        if top in (0xA, 0xB):
            d = w & 0xFFF; d -= 0x1000 if d & 0x800 else 0
            if addr <= a + 4 + 2 * d < end: labels.add(a + 4 + 2 * d)
        elif w >> 8 in (0x89, 0x8B, 0x8D, 0x8F):
            d = w & 0xFF; d -= 0x100 if d & 0x80 else 0
            if addr <= a + 4 + 2 * d < end: labels.add(a + 4 + 2 * d)
    lab = lambda t: ".L%08x" % t
    a = addr
    zero_run = 0
    while a < end:
        # corrida larga de ceros (relleno) -> .space
        if a not in data4 and a not in data2:
            j = a
            while j < end and dc[j - addr] == 0 and j not in data4 and j not in data2:
                j += 1
            if j - a >= 16:
                if a in labels: L.append(lab(a) + ":")
                L.append("\t.space %d\t\t\t! relleno de ceros (0x%08X..0x%08X)" % (j - a, a, j))
                a = j
                continue
        if a in labels:
            L.append(lab(a) + ":")
        if a in data4:
            L.append("\t.long 0x%08x" % struct.unpack_from("<I", dc, a - addr)[0]); a += 4; continue
        if a in data2:
            L.append("\t.word 0x%04x" % words[a]); a += 2; continue
        w = words[a]
        t = ins.get(a, ".word 0x%04x" % w)
        m = re.match(r"(mov\.[lw]|mova)\t0x([0-9a-f]+),(r\d+)", t)
        b = re.match(r"(bra|bsr|bt|bf|bt\.s|bf\.s|bt/s|bf/s)\t0x([0-9a-f]+)$", t)
        if m:
            tgt = int(m.group(2), 16)
            ref = lab(tgt) if tgt in labels else "@(%d,pc)" % (tgt - a)
            t = "%s %s,%s" % (m.group(1), ref if tgt in labels else ref, m.group(3))
            if tgt not in labels:
                t += "\t\t! literal fuera de la zona: 0x%08X" % tgt
        elif b:
            tgt = int(b.group(2), 16)
            t = "%s %s" % (b.group(1).replace("bt.s", "bt/s").replace("bf.s", "bf/s"), lab(tgt) if tgt in labels else ".+%d" % (tgt - a))
        elif t.startswith(".word"):
            pass
        else:
            t = re.sub(r"\s*!.*$", "", t).replace("\t", " ")
        L.append("\t" + t)
        a += 2
    return L


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--fmem1-dec", default=str(HERE.parents[1] / "build" / "gdi-from-rom" / "cache" / "ax3201p01.fmem1.dec"))
    a = ap.parse_args()
    import importlib.util
    spec = importlib.util.spec_from_file_location("dc_conversion", HERE / "dc_conversion.py")
    conv = importlib.util.module_from_spec(spec); spec.loader.exec_module(conv)
    fmem = Path(a.fmem1_dec).read_bytes()
    img = conv.build_track04(fmem)
    aw_img = fmem[conv.FMEM_SKIP:conv.FMEM_SKIP + conv.PAYLOAD]
    tab = json.loads((HERE / "dc_conversion.json").read_text())
    notes = json.loads(ANNOT.read_text()) if ANNOT.exists() else {}
    out = ["! dc_conversion.S: conversión AW -> DC del programa de KOF XI (autor original: megavolt, dreamcast-talk.com).",
           "! GENERADO por zones_to_asm.py desde dc_conversion.json; reensambla a los mismos bytes (test_dc_conversion_asm.py).",
           "! Las direcciones son las del juego en RAM (0x8C010000 = inicio del track04). Cada zona sustituye a las instrucciones de Atomiswave.",
           "\t.text", "\t.little", ""]
    for z in tab["zones"]:
        addr = int(z["addr"], 16)
        out.append("! ---- zona %s (%d B) ----" % (z["addr"], len(z["dc"]) // 2))
        note = notes.get(z["addr"], {})
        text = note if isinstance(note, str) else note.get("note", "")
        hints = [] if isinstance(note, str) else [int(x, 16) for x in note.get("data4", [])]
        for ln in text.splitlines():
            out.append("! " + ln)
        dc = bytes.fromhex(z["dc"])
        a0 = addr & ~1 if (addr & 1 or len(dc) & 1) else addr
        if len(dc) <= 48:          # zonas chicas: el original de Atomiswave como comentario (qué se anuló o cambió)
            a1 = (addr + len(dc) + 1) & ~1
            for ad, tx in sorted(disasm(aw_img[a0 - BASE:a1 - BASE], a0).items()):
                out.append("!   AW 0x%08X: %s" % (ad, re.sub(r"\s+", " ", tx.split("!")[0]).strip()))
        out.append("\t.org 0x%x" % (a0 - BASE))
        out += zone_asm(addr, dc, notes, img, hints)
        out.append("")
    Path(a.out).write_text("\n".join(out) + "\n")
    print("escrito", a.out, len(out), "líneas")


if __name__ == "__main__":
    main()
