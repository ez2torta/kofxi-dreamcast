#!/usr/bin/env python3
"""Inventario de ADX: arcade (fs_extracted/*ADX*.ADX) y PS2 JP (KOFXIBGM.AFS: ADX directos y dentro de contenedores).

  python3 -I inventario_adx.py --afs build/musica-mapeo/work/KOFXIBGM.AFS --aw fs_extracted --out build/musica-mapeo/inventario.json

Contenedor del AFS (visto en los datos, no documentado): u32 0, u32 N, y N pares (offset, tamaño) relativos al inicio de la entrada.
Datos de loop del ADX: versión 3 en 0x18, versión 4 en 0x2C (flag, inicio en muestras, offset, fin en muestras, offset).
"""
import argparse, json, struct
from pathlib import Path


def parse_adx(b, o=0):
    """Cabecera ADX en b[o:], o None si no lo es. No valida el cuerpo."""
    if len(b) < o + 0x20 or b[o:o + 2] != b"\x80\x00":
        return None
    off = struct.unpack(">H", b[o + 2:o + 4])[0]
    enc, bs, bd, ch = b[o + 4], b[o + 5], b[o + 6], b[o + 7]
    sr, ns = struct.unpack(">II", b[o + 8:o + 16])
    ver = b[o + 0x12]
    if enc != 3 or bs != 18 or bd != 4 or ch not in (1, 2) or not 4000 <= sr <= 48000 or off < 0x14 or off > 0x1000 or ver not in (3, 4, 5):
        return None
    base = {3: 0x18, 4: 0x2C}.get(ver)
    loop = None
    if base and len(b) >= o + base + 20:
        flag, ls, lso, le, leo = struct.unpack(">5I", b[o + base:o + base + 20])
        if flag == 1:
            loop = {"start": ls, "end": le}
    return {"ch": ch, "sr": sr, "samples": ns, "sec": round(ns / sr, 2), "ver": ver, "data_off": off + 4, "loop": loop}


def afs_entries(f):
    f.seek(0); h = f.read(8)
    assert h[:3] == b"AFS", "no es un AFS"
    n = struct.unpack("<I", h[4:8])[0]
    t = f.read(8 * n)
    return [struct.unpack("<II", t[i * 8:i * 8 + 8]) for i in range(n)]


def scan_afs(path):
    out = []
    with open(path, "rb") as f:
        for i, (o, s) in enumerate(afs_entries(f)):
            f.seek(o); b = f.read(s)
            a = parse_adx(b)
            if a:
                out.append(dict(a, entry=i, sub=None, offset=o, size=s)); continue
            if len(b) >= 8 and struct.unpack("<I", b[:4])[0] == 0:
                n = struct.unpack(">I", b[4:8])[0]
                if 0 < n < 4096 and 8 + 8 * n <= len(b):
                    for k in range(n):
                        so, ss = struct.unpack(">II", b[8 + 8 * k:16 + 8 * k])
                        a = parse_adx(b, so) if so + ss <= len(b) else None
                        if a:
                            out.append(dict(a, entry=i, sub=k, offset=o + so, size=ss))
    return out


def scan_aw(folder):
    out = []
    for p in sorted(Path(folder).glob("*ADX*")):
        b = p.read_bytes()
        a = parse_adx(b)
        if a:
            out.append(dict(a, file=p.name, size=len(b)))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--afs", required=True); ap.add_argument("--aw", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    ps2, aw = scan_afs(a.afs), scan_aw(a.aw)
    Path(a.out).write_text(json.dumps({"ps2": ps2, "aw": aw}, indent=1))
    for name, L in (("PS2", ps2), ("AW", aw)):
        st = [x for x in L if x["ch"] == 2]
        print(name, len(L), "ADX;", len(st), "estéreo;", sum(1 for x in L if x["sec"] >= 10), ">=10 s;", sum(1 for x in L if x["loop"]), "con loop")
