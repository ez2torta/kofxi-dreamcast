#!/usr/bin/env python3
"""Capacidad del filesystem G1ROM de KOF XI: cuántos records, cuánto espacio libre por segmento y cuántos records sobran en la tabla.

  python3 -I fs_capacity.py [--dec-dir build/gdi-from-rom/cache]
Solo lectura; usa src/g1rom_fs.py (el parser del repositorio).
"""
import argparse, collections, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
import g1rom_fs as g

SEGMENTOS = {0: (0, 0x06000000), 1: (0x06000000, 0x0C000000), 2: (0x0C000000, 0x0E000000)}   # mrom1-3, mrom4-6, mrom7
TABLA_RESERVADA = 0x11000


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dec-dir", default=str(ROOT / "build" / "gdi-from-rom" / "cache"))
    mpr = g.build_mpr_data_from_decrypted(ap.parse_args().dec_dir, verbose=False)
    fs = g.parse_filesystem(mpr)
    files = [e for e in fs.entries if not e.is_dir]
    print("records (con cabecera): %d | archivos: %d | directorios: %d" % (fs.entry_count, len(files), len(fs.entries) - len(files)))
    print("tabla: %d B usados de %d B reservados -> %d records libres" % (fs.entry_count * 64, TABLA_RESERVADA, TABLA_RESERVADA // 64 - fs.entry_count))
    for k, (lo, hi) in SEGMENTOS.items():
        fl = [e for e in files if lo <= e.offset < hi]
        fin = max(e.offset + e.size for e in fl)
        print("segmento %d [0x%08X..0x%08X): copia de la tabla %s | %d archivos, %.1f MiB | libre al final: %.2f MiB" % (
            k, lo, hi, "OK" if mpr[lo:lo + 16] == g.MAGIC else "FALTA", len(fl), sum(e.size for e in fl) / 2**20, (hi - fin) / 2**20))
    ext = collections.Counter(e.name.rsplit(".", 1)[-1].lower() if "." in e.name else "-" for e in files)
    print("por extensión:", dict(ext.most_common(8)))


if __name__ == "__main__":
    main()
