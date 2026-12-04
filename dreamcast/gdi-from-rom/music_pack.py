#!/usr/bin/env python3
"""Paquete de música alternativa (PS2 arrange) para el GDI de Dreamcast. EXPERIMENTAL.

  python3 -I music_pack.py build --roms roms --afs KOFXIBGM.AFS --map dreamcast/audio-mapeo/mapa-musica.csv --out build/music-pack

Dos versiones por pista: 'arcade' (la original) y 'arrange' (la de PS2 reducida a 24 kHz estéreo, el mismo formato que la arcade, para no
pedirle a la consola más lectura ni más muestras por segundo). Los endings no entran (ver docs/plans/plan-musica-dreamcast.md).

El record de un archivo del filesystem G1ROM guarda un solo tamaño y la ROM está llena (menos de 3 MB libres). Por eso las pistas del
paquete se mudan a una zona virtual que empieza justo después de la mask ROM 7 (desplazamiento plano 0xE004000: la cola de 8 sectores del
track03 va antes), y el builder amplía el track03 con ella. El juego deduce el banco del desplazamiento (banco = F // 0x6000000; la dirección
AW es F + banco * 0x02000000) y los records los lee el driver del banco 0, así que alcanza con cambiar los records.
  * banco 2: F de 0xE004000 a 0x12000000, banco 3: de 0x12011000 a 0x18000000 (los primeros 0x11000 del banco los pisa el cálculo del
    desplazamiento relativo al record 3, ver el informe del 24-nov);
  * cada pista mide S = la mayor de las dos versiones redondeada a sectores, y ambas se rellenan con ceros hasta S;
  * en el disco hay dos bloques iguales en disposición: la ventana arcade (donde el juego la espera) y la copia arrange, W sectores después:
    el driver suma delta1 = W cuando el menú elige ARRANGE.
Las pistas se toman por prioridad hasta llenar la zona; si alguna no cabe, quedan como en el arcade y se informa.
"""
import argparse, csv, importlib.util, json, struct, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "src"))
import g1rom_fs as G      # noqa: E402

F0 = 0xE004000                     # justo después de la cola (8 sectores) del track03
BANK3 = 0x12000000
BANK3_FIRST = 0x12011000           # los primeros 0x11000 de un banco no se usan (ver arriba)
F_END = 0x18000000                 # el banco 3 llega hasta aquí (96 MiB por banco)
FAD_BASE = 0xB18A                  # FAD de un desplazamiento plano F: FAD_BASE + (F >> 11)
SECTOR = 0x800

VARIANTS = ("arcade", "arrange")   # el índice es la selección del menú (sel del driver)
ARRANGE_RATE = 24000               # la frecuencia de la música del arcade
EXCLUDED = tuple("ADX%04X" % i for i in range(0x155, 0x15E))     # Endings 1 a 9

# Prioridad: el opening, las pantallas de selección y los temas de combate; el resto, en el orden del CSV.
PRIORITY = ["ADX0129", "ADX0084", "ADX00AF",
            "ADX0055", "ADX0056", "ADX0057", "ADX0058", "ADX0059", "ADX005A", "ADX0080", "ADX0081", "ADX0082", "ADX0083",
            "ADX00AD", "ADX00AE", "ADX00B3", "ADX0151", "ADX0152", "ADX0153"]


def _load(name, path=None):
    sp = importlib.util.spec_from_file_location(name, path or HERE / (name + ".py"))
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


def afs_entries(path):
    afs = Path(path).read_bytes()
    n = struct.unpack_from("<I", afs, 4)[0]
    tab = [struct.unpack_from("<II", afs, 8 + 8 * i) for i in range(n)]
    return lambda i: afs[tab[i][0]:tab[i][0] + tab[i][1]]


def place(sizes, order):
    """Coloca en la zona virtual las pistas de `order` (lista de ids) con tamaños S de `sizes`. Devuelve ({id: F}, F final, excluidas)."""
    cur, pos, skipped = F0, {}, []
    for tid in order:
        S = sizes[tid]
        c = cur
        if c < BANK3 and c + S > BANK3:
            c = BANK3_FIRST                  # un archivo no cruza el cambio de banco
        if BANK3 <= c < BANK3_FIRST:
            c = BANK3_FIRST
        if c + S > F_END:
            skipped.append(tid)
            continue
        pos[tid] = c
        cur = c + S
    return pos, cur, skipped


def build(roms_dir, afs_path, map_csv, out_dir, cache=None, log=print, arrange_process="none"):
    roms = _load("roms")
    sw = _load("audio_swap")
    out = Path(out_dir)
    if out.exists() and any(out.iterdir()):
        raise SystemExit("--out existe y no está vacío")
    out.mkdir(parents=True, exist_ok=True)
    dec = roms.decrypt_set(roms_dir, cache or str(ROOT / "build" / "gdi-from-rom" / "cache"), log)
    mpr = b"".join(dec[m] for m in roms.MROMS)
    by = {e.name: e for e in G.parse_filesystem(mpr).entries if not e.is_dir}
    rows = {r["id"]: r for r in csv.DictReader(open(map_csv, encoding="utf-8"))}
    afs = afs_entries(afs_path)
    order = [t for t in PRIORITY if t in rows] + [t for t in rows if t not in PRIORITY]
    order = [t for t in order if t not in EXCLUDED]
    data, sizes = {}, {}
    for tid in order:
        e = by[tid + ".ADX"]
        arcade = mpr[e.offset:e.offset + e.size]
        arr = sw.adx_resample(afs(int(rows[tid]["arrange_afs_entry"])), ARRANGE_RATE, process=sw.make_process(arrange_process))
        a, r = sw.adx_info(arcade), sw.adx_info(arr)
        if (r["sr"], r["ch"]) != (a["sr"], a["ch"]):
            raise SystemExit("%s: el arrange queda en %d Hz %d canales y el arcade en %d Hz %d" % (tid, r["sr"], r["ch"], a["sr"], a["ch"]))
        if bool(sw.adx_loop(arcade)) != bool(sw.adx_loop(arr)):
            raise SystemExit("%s: el loop del arrange no coincide con el del arcade" % tid)
        data[tid] = (arcade, arr)
        sizes[tid] = -(-max(len(arcade), len(arr)) // SECTOR) * SECTOR
        log("  %s %-34s %6.2f MB" % (tid, rows[tid].get("nombre", ""), sizes[tid] / 2**20))
    pos, f_end, skipped = place(sizes, order)
    tracks = []
    for tid in order:
        if tid not in pos:
            continue
        for tag, b in zip(VARIANTS, data[tid]):
            (out / ("%s.%s" % (tid, tag))).write_bytes(b)
        tracks.append({"id": tid, "name": tid + ".ADX", "index": by[tid + ".ADX"].index, "F": pos[tid], "S": sizes[tid],
                       "title": rows[tid].get("nombre", ""), "arcade": len(data[tid][0]), "arrange": len(data[tid][1])})
    W = f_end - F0
    man = {"F0": F0, "F_end": f_end, "W": W, "variants": list(VARIANTS), "tracks": tracks, "skipped": skipped, "arrange_process": arrange_process,
           "lo_fad": FAD_BASE + (F0 >> 11), "hi_fad": FAD_BASE + (f_end >> 11),
           "delta1": W >> 11, "delta2": 0}
    (out / "manifest.json").write_text(json.dumps(man, indent=1, ensure_ascii=False))
    log("paquete: %d pistas en la zona virtual (%.1f MB; ventana de %.1f MB), %d no caben: %s" % (
        len(tracks), sum(t["S"] for t in tracks) / 2**20, W / 2**20, len(skipped), ", ".join(skipped) or "-"))
    return man


def load(pack_dir):
    return json.loads((Path(pack_dir) / "manifest.json").read_text())


def window(pack_dir, man, which):
    """Bytes de la ventana de música (de F0 a F_end) con la versión `which` ('arcade' o 'arrange'); los huecos van en ceros."""
    pack = Path(pack_dir)
    buf = bytearray(man["W"])
    for t in man["tracks"]:
        b = (pack / ("%s.%s" % (t["id"], which))).read_bytes()
        o = t["F"] - man["F0"]
        buf[o:o + len(b)] = b
    return bytes(buf)


def patch_records(dec, man):
    """Apunta los records de las pistas del paquete a la zona virtual, en la tabla principal y en las copias de cada segmento."""
    roms = _load("roms")
    m1, m4, m7 = roms.MROMS[0], roms.MROMS[3], roms.MROMS[6]
    out = dict(dec)
    for m in (m1, m4, m7):
        out[m] = bytearray(dec[m])
    for t in man["tracks"]:
        for m, val in ((m1, t["F"]), (m4, t["F"] - 0xC000000), (m7, t["F"] - 0xC000000)):
            o = t["index"] * 64
            rec = out[m][o:o + 64]
            if rec[16:16 + len(t["name"])] != t["name"].encode():
                raise ValueError("el record %d no es %s" % (t["index"], t["name"]))
            struct.pack_into("<II", out[m], o + 8, val, t["S"])
    for m in (m1, m4, m7):
        out[m] = bytes(out[m])
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--roms", required=True); b.add_argument("--afs", required=True); b.add_argument("--map", required=True); b.add_argument("--out", required=True)
    b.add_argument("--arrange-process", default="none", help="none | gain:<dB> | comp  (volumen del arrange antes del ADX)")
    a = ap.parse_args()
    build(a.roms, a.afs, a.map, a.out, arrange_process=a.arrange_process)


if __name__ == "__main__":
    main()
