#!/usr/bin/env python3
"""Arma un GDI de prueba: el loader como 1ST_READ.BIN y el juego detrás, en track04.

  track03.iso: igual que el original salvo el largo del registro de directorio de 1ST_READ.BIN
               (sigue en el LBA 450000).
  track04.iso: loader rellenado a LOADER_SECTORS sectores + track04 del juego (GAME_LBA en main.c).
  track01/02 y el .gdi se copian. No modifica la carpeta de origen.

--qr-v11: actualiza el rematch rápido de Mad Gear de v10 a v11 (42 bytes, ../madgear-qr/); aborta si la base no es Mad Gear.

--unpatch-layer: la carpeta de origen trae la capa de botones ya aplicada; se revierte a
  track04 original y se comprueba su SHA-256 antes de usarlo.
"""
import argparse, hashlib, importlib.util, shutil, struct, sys
from pathlib import Path

LOADER_SECTORS = 256          # debe coincidir con GAME_LBA - 450000 en main.c
GAME_LBA = 450000 + LOADER_SECTORS   # LBA del .gdi; el loader lee en FAD = LBA + 150
T3_BASE = 45000
ORIG_SHA = "93c36dae070118d1f541d06778e0c70ac6e6589efe4bb78c3bd2224287b1c609"
MADGEAR_SHA = "12cdc315484a6e845259880be7ba57968a89034519aa0936c0bb7b3fc5d04429"   # kofxi_madgear_gdi, ver su README

here = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("layer", here.parent / "button-layer" / "layer.py")
L = importlib.util.module_from_spec(spec); spec.loader.exec_module(L)
sys.path.insert(0, str(here.parent / "games"))
from registry import GAMES     # noqa: E402


def unpatch(img):
    L.unpatch(img)          # gancho, literales de gatillo y las dos zonas de ceros (incluye la capa de versiones anteriores)


def load_apply_qr():
    path = here.parent / "madgear-qr" / "apply_qr.py"
    if not path.exists():
        raise SystemExit("--qr-v11: el rematch de Mad Gear no está incluido en este repositorio")
    sp = importlib.util.spec_from_file_location("apply_qr", path)
    m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    return m


def own_driver():
    sp = importlib.util.spec_from_file_location("own_driver", here.parent / "gdi-from-rom" / "own_driver.py")
    o = importlib.util.module_from_spec(sp); sp.loader.exec_module(o)
    return o


def set_1st_read_len(t3, length):
    """Cambia el largo (ambos endian) del registro 1ST_READ.BIN en el directorio raíz de track03."""
    pvd = 16 * 2048
    assert t3[pvd + 1:pvd + 6] == b"CD001"
    root_ext, root_len = struct.unpack("<I", t3[pvd + 158:pvd + 162])[0], struct.unpack("<I", t3[pvd + 166:pvd + 170])[0]
    base = (root_ext - T3_BASE) * 2048
    i = 0
    while i < root_len and t3[base + i]:
        n = t3[base + i]
        name = bytes(t3[base + i + 33:base + i + 33 + t3[base + i + 32]])
        if name == b"1ST_READ.BIN;1":
            ext = struct.unpack("<I", t3[base + i + 2:base + i + 6])[0]
            assert ext == 450000, ext
            t3[base + i + 10:base + i + 14] = struct.pack("<I", length)
            t3[base + i + 14:base + i + 18] = struct.pack(">I", length)
            return
        i += n
    raise SystemExit("no se encontró 1ST_READ.BIN en track03")


def set_choice(loader, magic, n):
    """Deja el layout n del menú como el inicial de P1 y P2 en el bloque web_cfg del loader (menu_draw.h); igual que web/core.js."""
    b, pos = bytearray(loader), []
    i = b.find(magic)
    while i >= 0:
        if i + 24 <= len(b) and b[i + 8] == 2 and sum(b[i:i + 23]) & 255 == b[i + 23]:
            pos.append(i)
        i = b.find(magic, i + 1)
    if len(pos) != 1:
        raise SystemExit("el loader no tiene un único bloque de configuración %s" % magic.decode())
    i = pos[0]
    b[i + 9] = b[i + 10] = n
    b[i + 23] = sum(b[i:i + 23]) & 255
    return bytes(b)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, help="carpeta con el GDI del juego")
    ap.add_argument("--game", default="kofxi", choices=sorted(GAMES))
    ap.add_argument("--loader", help="por defecto, el compilado para ese juego")
    ap.add_argument("--choice", type=int, help="layout inicial de P1 y P2 (índice en el menú del loader)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--unpatch-layer", action="store_true")
    ap.add_argument("--pad-sectors", type=int, default=64, help="sectores de ceros tras el juego: leer hasta el último sector del track falla en la consola real; el loader lee 640")
    ap.add_argument("--qr-v11", action="store_true", help="rematch rápido v10 -> v11 sobre una base Mad Gear")
    a = ap.parse_args()
    G = GAMES[a.game]
    if G.id != "kofxi" and (a.unpatch_layer or a.qr_v11):
        raise SystemExit("--unpatch-layer y --qr-v11 son solo de KOF XI")
    src, out = Path(a.src), Path(a.out)
    if out.exists() and any(out.iterdir()):
        raise SystemExit("--out existe y no está vacío")
    gdis = list(src.glob("*.gdi"))
    assert len(gdis) == 1, "debe haber un .gdi"
    game = bytearray((src / "track04.iso").read_bytes())
    if a.unpatch_layer:
        unpatch(game)
    if a.qr_v11:
        apply_qr = load_apply_qr()
        try:
            print("rematch v11:", apply_qr.apply(game))
        except ValueError as e:
            raise SystemExit("--qr-v11: %s" % e)
    tj = src / "toggle_adx.json"
    if tj.exists():     # música alternativa (solo driver propio): el builder dejó las dos versiones en el track03; aquí va la tabla del driver
        import json
        t = json.loads(tj.read_text())
        own_driver().set_intro_table(game, t["lo_fad"], t["hi_fad"], t["delta1"], t["delta2"])
        print("música alternativa: FAD %d..%d, arrange a +%d sectores" % (t["lo_fad"], t["hi_fad"], t["delta1"]))
    sha = hashlib.sha256(game).hexdigest()
    if G.id == "ngbc":
        from registry import recipe
        if sha != recipe()["sha256_track04"]:
            raise SystemExit("el track04 no es el de la receta de NGBC (SHA-256 %s)" % sha)
        print("track04 del juego sha256", sha, "(NGBC)")
    else:
        print("track04 del juego sha256", sha, "(original)" if sha == ORIG_SHA else "(Mad Gear)" if sha == MADGEAR_SHA else "(Mad Gear + rematch v11)" if a.qr_v11 and sha != ORIG_SHA else "(ROM hackeada / distinta del original)")
    if len(game) != G.sectors * 2048:
        raise SystemExit("track04 de %d B, se esperaban %d sectores" % (len(game), G.sectors))
    loader = Path(a.loader or here / G.loader / "1ST_READ.BIN").read_bytes()
    if a.choice is not None:
        loader = set_choice(loader, G.web_cfg, a.choice)
    if len(loader) > LOADER_SECTORS * 2048:
        raise SystemExit("loader de %d B no cabe en %d sectores" % (len(loader), LOADER_SECTORS))
    out.mkdir(parents=True, exist_ok=True)
    for f in src.iterdir():
        if f.name in ("track03.iso", "track04.iso", "toggle_adx.json") or f.suffix in (".md", ".txt", ".ips", ".py", ".variant"):
            continue
        shutil.copy2(f, out / f.name)
    t3 = bytearray((src / "track03.iso").read_bytes())
    set_1st_read_len(t3, len(loader))
    (out / "track03.iso").write_bytes(t3)
    (out / "track04.iso").write_bytes(loader + bytes(LOADER_SECTORS * 2048 - len(loader)) + bytes(game) + bytes(a.pad_sectors * 2048))
    print("GDI en", out, "| loader", len(loader), "B | juego en LBA", GAME_LBA, "= FAD", GAME_LBA + 150)


main()
