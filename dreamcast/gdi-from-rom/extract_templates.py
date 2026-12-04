#!/usr/bin/env python3
"""Extrae UNA VEZ las plantillas del disco base (todo lo que NO sale de las ROM) y las guarda comprimidas en templates/.

  python3 -I extract_templates.py --ref "<carpeta del GDI de referencia>"

Plantillas: track01.iso, track02.raw, la cabecera de track03 (IP.BIN + ISO9660, 0x96000 B antes de las mask-ROM), la cola de track03
(8 sectores tras las mask-ROM) y el texto del .gdi. Es contenido de arranque de un disco base de otro juego (volumen «METAL SLUG 6»,
IP.BIN con título «King of Fighters XI»); ver NOTICE.md. Una vez generadas, el GDI de referencia deja de hacer falta: assemble.py comprueba
que lo ensamblado reproduce los SHA-256 de referencia guardados en templates.json.
"""
import argparse, hashlib, json, lzma, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HEAD_LEN = 0x96000
MROM_TOTAL = 7 * (32 << 20)


def sha(b):
    return hashlib.sha256(bytes(b)).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", required=True)
    a = ap.parse_args()
    ref = Path(a.ref)
    t1 = (ref / "track01.iso").read_bytes()
    t2 = (ref / "track02.raw").read_bytes()
    with open(ref / "track03.iso", "rb") as f:
        head = f.read(HEAD_LEN)
        f.seek(HEAD_LEN + MROM_TOTAL)
        tail = f.read()
    t3_sha = hashlib.sha256()
    with open(ref / "track03.iso", "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            t3_sha.update(chunk)
    gdis = list(ref.glob("*.gdi"))
    assert len(gdis) == 1
    manifest = HERE / "templates.json"
    if manifest.exists():                     # no reemplazar el manifiesto de referencia con las piezas de otro disco
        known = json.loads(manifest.read_text())["files"]
        got = {"track01.iso": t1, "track02.raw": t2, "track03_head.bin": head, "track03_tail.bin": tail}
        bad = [n for n, d in got.items() if sha(d) != known[n]["sha256"]]
        if bad:
            sys.exit("ese GDI no es el de referencia; difieren: %s. No se escribió nada." % ", ".join(bad))
    out = HERE / "templates"
    out.mkdir(exist_ok=True)
    items = {"track01.iso": t1, "track02.raw": t2, "track03_head.bin": head, "track03_tail.bin": tail}
    man = {"what": "plantillas del disco base (no salen de las ROM); ver NOTICE.md", "donor_volume": "METAL SLUG 6",
           "head_len": HEAD_LEN, "files": {}, "track03_donor_sha256": t3_sha.hexdigest(), "track03_len": HEAD_LEN + MROM_TOTAL + len(tail),
           "gdi": gdis[0].read_text()}
    for name, data in items.items():
        (out / (name + ".xz")).write_bytes(lzma.compress(data, preset=9))
        man["files"][name] = {"len": len(data), "sha256": sha(data)}
    (HERE / "templates.json").write_text(json.dumps(man, indent=1) + "\n")
    print("plantillas en", out, {k: v["len"] for k, v in man["files"].items()}, "| track03 donante", man["track03_donor_sha256"][:16])


if __name__ == "__main__":
    main()
