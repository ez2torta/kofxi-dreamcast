#!/usr/bin/env python3
"""Arma la carpeta del GDI base (track01..04 + disc.gdi) a partir de las ROM de Atomiswave, sin el GDI original.

  python3 -I assemble.py --roms roms --out build/gdi-from-rom/base [--volume "KOF XI" | --keep-donor-volume]

Piezas: track04 = programa descifrado + conversión a Dreamcast (dc_conversion.py); track03 = cabecera (plantilla) + mrom1..7 descifradas +
cola (plantilla); track01 y track02 = plantillas; disc.gdi = texto de las plantillas. Antes de renombrar el volumen se comprueba que lo ensamblado
con el volumen del disco donante da exactamente los SHA-256 de referencia (templates.json y dc_conversion.json).
Salida: la carpeta que espera dreamcast/loader/make_gdi.py --src.
"""
import argparse, hashlib, importlib.util, lzma, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / (name + ".py"))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


sys.path.insert(0, str(HERE.parent / "games"))
from registry import GAMES, build_ngbc_track04     # noqa: E402
roms = _load("roms")
conv = _load("dc_conversion")


def load_templates(base):
    """Manifiesto de `base`/templates.json; comprueba que estén las plantillas."""
    T = json.loads((base / "templates.json").read_text())
    missing = [n for n in T["files"] if not (base / "templates" / (n + ".xz")).exists()]
    if missing:
        raise SystemExit("faltan plantillas en %s: `make dc-templates REF=<carpeta del GDI de referencia>`, "
                         "o `make dc-gdi TEMPLATES=generated` (experimental)" % (base / "templates"))
    return T


def template(base, T, name):
    data = lzma.decompress((base / "templates" / (name + ".xz")).read_bytes())
    want = T["files"][name]
    if len(data) != want["len"] or hashlib.sha256(data).hexdigest() != want["sha256"]:
        raise SystemExit("plantilla %s dañada (SHA-256 distinto)" % name)
    return data


def rename_volume(data, donor, new, expect):
    """Cambia el volumen `donor` por `new` (mismo largo, relleno con espacios). `expect` = apariciones esperadas."""
    n = data.count(donor)
    if n != expect:
        raise SystemExit("se esperaban %d apariciones del volumen donante y hay %d" % (expect, n))
    return data.replace(donor, new.encode().ljust(len(donor))[:len(donor)])


def build(roms_dir, out_dir, cache=None, volume="KOF XI", log=print, driver="megavolt", replace=None, music=None, templates=None, game="kofxi"):
    tdir = Path(templates) if templates else HERE
    T = load_templates(tdir)
    donor = T["donor_volume"].encode()
    out = Path(out_dir)
    if out.exists() and any(out.iterdir()):
        raise SystemExit("--out existe y no está vacío")
    if game != "kofxi" and (driver != "megavolt" or replace or music or not templates):
        raise SystemExit("%s: solo con plantillas generadas y su conversión (sin driver propio, música ni reemplazos)" % game)
    dec = roms.decrypt_set(roms_dir, cache, log) if game == "kofxi" else roms.decrypt_game(game, roms_dir, cache, log)
    toggle_info = None
    if music:               # EXPERIMENTAL: música alternativa (PS2 arrange) en una zona virtual tras la mask ROM 7; solo con el driver propio
        if driver != "own":
            raise SystemExit("--music-pack necesita --driver own (la redirección vive en el driver propio)")
        mp = _load("music_pack")
        man = mp.load(music)
        dec = mp.patch_records(dec, man)
        toggle_info = {"name": "music-pack", "lo_fad": man["lo_fad"], "hi_fad": man["hi_fad"], "delta1": man["delta1"], "delta2": man["delta2"]}
        log("*** música alternativa (experimental): %d pistas, ventana de %.1f MB ***" % (len(man["tracks"]), man["W"] / 2**20))
    if replace:             # EXPERIMENTAL: archivos del filesystem G1ROM reemplazados (audio_swap.py); el track03 deja de ser el de referencia
        log("*** archivos reemplazados (experimental): %s ***" % ", ".join(sorted(replace)))
        dec = _load("audio_swap").replace_files(dec, replace)
    # track04 (conversión a DC) -> comprueba su SHA-256 de referencia
    if game == "ngbc":
        track04 = build_ngbc_track04(dec["fmem"])
    elif driver == "own":                # EXPERIMENTAL: driver de GD-ROM propio (own_driver.py); el camino predeterminado es el de megavolt
        log("*** driver de GD-ROM PROPIO (experimental, sin probar en consola) ***")
        track04 = _load("own_driver").build_track04_own(dec[roms.FMEM])
    elif driver == "megavolt":
        track04 = conv.build_track04(dec[roms.FMEM])
    else:
        raise SystemExit("driver desconocido: %s" % driver)
    mroms = [dec[n] for n in roms.MROMS] if game == "kofxi" else dec["mroms"]
    # track03: cabecera + mask-ROM + cola; el SHA-256 del conjunto con el volumen donante debe ser el de referencia
    head, tail = template(tdir, T, "track03_head.bin"), template(tdir, T, "track03_tail.bin")
    h = hashlib.sha256(head)
    for m in mroms:
        h.update(m)
    h.update(tail)
    if not replace and not music and h.hexdigest() != T["track03_donor_sha256"]:
        raise SystemExit("track03 ensamblado no coincide con el SHA-256 de referencia: algo no cuadra (plantilla o ROM)")
    t1 = template(tdir, T, "track01.iso")
    t1_donor_ok = hashlib.sha256(t1).hexdigest() == T["files"]["track01.iso"]["sha256"]
    assert t1_donor_ok
    if volume:
        head = rename_volume(head, donor, volume, head.count(donor))
        t1 = rename_volume(t1, donor, volume, t1.count(donor)) if donor in t1 else t1
    out.mkdir(parents=True, exist_ok=True)
    (out / "track01.iso").write_bytes(t1)
    (out / "track02.raw").write_bytes(template(tdir, T, "track02.raw"))
    with open(out / "track03.iso", "wb") as f:
        f.write(head)
        for m in mroms:
            f.write(m)
        f.write(tail)
        if music:           # ventana arcade (donde el juego la espera) + copia arrange, iguales en disposición
            for which in man["variants"]:
                f.write(mp.window(music, man, which))
    (out / "track04.iso").write_bytes(track04)
    (out / "disc.gdi").write_text(T["gdi"])
    if toggle_info:
        (out / "toggle_adx.json").write_text(json.dumps(toggle_info, indent=1))
    log("base armada en %s (volumen %s)" % (out, volume or "donante"))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--roms", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--cache", default=str(HERE.parents[1] / "build" / "gdi-from-rom" / "cache"))
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--volume", help="por defecto, el del juego")
    g.add_argument("--keep-donor-volume", action="store_true")
    ap.add_argument("--driver", choices=["megavolt", "own"], default="megavolt", help="own = driver de GD-ROM propio, EXPERIMENTAL")
    ap.add_argument("--replace-file", action="append", default=[], metavar="NOMBRE=RUTA", help="EXPERIMENTAL: reemplaza un archivo del filesystem (p. ej. ADX0129.ADX=nuevo.adx); repetible")
    ap.add_argument("--music-pack", metavar="DIR", help="EXPERIMENTAL (solo --driver own): paquete de música de music_pack.py; se elige en el menú (B)")
    ap.add_argument("--templates", metavar="DIR", help="carpeta con templates.json y templates/ (por defecto, la de este script)")
    ap.add_argument("--game", default="kofxi", choices=sorted(GAMES))
    a = ap.parse_args()
    rep = {k: Path(v).read_bytes() for k, v in (x.split("=", 1) for x in a.replace_file)} or None
    build(a.roms, a.out, a.cache, None if a.keep_donor_volume else a.volume or GAMES[a.game].volume, driver=a.driver, replace=rep, music=a.music_pack, templates=a.templates, game=a.game)
