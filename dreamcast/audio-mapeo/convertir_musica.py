#!/usr/bin/env python3
"""Convierte a MP3 las pistas de música largas (estéreo, >= 10 s) de arcade y de PS2 JP para poder escucharlas y emparejarlas.

  python3 -I convertir_musica.py --afs build/musica-mapeo/work/KOFXIBGM.AFS --aw fs_extracted --out build/musica-mapeo
Genera out/arcade/*.mp3, out/ps2/*.mp3 y out/mapa.csv (columna ps2_entry para rellenar). Necesita ffmpeg (adpcm_adx, libmp3lame).
Las carpetas generadas son material derivado de las ROM/ISO del usuario: no se versionan (build/ está ignorado).
"""
import argparse, csv, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import inventario_adx as I

MIN_SEC = 10


def to_mp3(src_bytes, dst, quality=2):
    with tempfile.NamedTemporaryFile(suffix=".adx") as t:
        t.write(src_bytes); t.flush()
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", t.name, "-codec:a", "libmp3lame", "-q:a", str(quality), str(dst)], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("%s: %s" % (dst, r.stderr.strip()[:200]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--afs", required=True); ap.add_argument("--aw", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out); (out / "arcade").mkdir(parents=True, exist_ok=True); (out / "ps2").mkdir(exist_ok=True)
    aw = [x for x in I.scan_aw(a.aw) if x["ch"] == 2 and x["sec"] >= MIN_SEC]
    ps = [x for x in I.scan_afs(a.afs) if x["ch"] == 2 and x["sec"] >= MIN_SEC]
    jobs, rows = [], []
    for x in aw:
        n = x["file"].split("_")[-1].replace(".ADX", "").replace(".adx", "")
        dst = out / "arcade" / ("%s_%03ds_%s.mp3" % (n, round(x["sec"]), "loop" if x["loop"] else "sinloop"))
        jobs.append((Path(a.aw) / x["file"], 0, None, dst))
        rows.append(["arcade", n, x["sr"], x["sec"], "si" if x["loop"] else "no", dst.name, ""])
    with open(a.afs, "rb") as f:
        for x in ps:
            f.seek(x["offset"]); data = f.read(x["size"])
            name = "e%03d" % x["entry"] + ("" if x["sub"] is None else ".%d" % x["sub"])
            dst = out / "ps2" / ("%s_%03ds_%dk.mp3" % (name, round(x["sec"]), x["sr"] // 1000))
            jobs.append((None, data, None, dst))
            rows.append(["ps2", name, x["sr"], x["sec"], "no (cabecera)", dst.name, ""])
    def run(j):
        src, data, _, dst = j
        to_mp3(Path(src).read_bytes() if src else data, dst)
    with ThreadPoolExecutor(max_workers=6) as ex:
        list(ex.map(run, jobs))
    with open(out / "mapa.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["origen", "id", "hz", "segundos", "loop", "archivo", "equivalente_en_el_otro (rellenar)"]); w.writerows(rows)
    print("convertidas: %d de arcade y %d de PS2" % (len(aw), len(ps)))


if __name__ == "__main__":
    main()
