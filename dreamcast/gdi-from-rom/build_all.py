#!/usr/bin/env python3
"""Un comando: ROM de Atomiswave -> GDI de Dreamcast con loader, menú de botones, cheats, gatillos y Mad Gear opcional.

  python3 -I dreamcast/gdi-from-rom/build_all.py --roms roms --out build/gdi-kofxi [--game ngbc] [--volume "KOF XI"] [--no-build-loader]

No lee ningún GDI previo. Pasos: (1) compila el loader si hace falta (necesita KOS y sh-elf-gcc: `source tools/kos/environ.sh`);
(2) assemble.py arma la base desde las ROM y comprueba los SHA-256 de referencia; (3) dreamcast/loader/make_gdi.py arma el disco final.
Requiere las ROM originales en --roms (KOF XI, set ax3201...; NGBC, set ax3301... o su .zip): se comprueba el SHA-256 de cada una.
NGBC: siempre con plantillas generadas; sin free play el layout inicial es JAPAN+COIN (moneda en L).
"""
import argparse, os, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "games"))
from registry import GAMES     # noqa: E402


def run(cmd, **kw):
    print("$", " ".join(str(c) for c in cmd))
    subprocess.run(cmd, check=True, **kw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--roms", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--game", default="kofxi", choices=sorted(GAMES))
    ap.add_argument("--volume", help="por defecto, el del juego")
    ap.add_argument("--keep-donor-volume", action="store_true")
    ap.add_argument("--driver", choices=["megavolt", "own"], default="megavolt", help="own = driver de GD-ROM propio, EXPERIMENTAL (camino aparte)")
    ap.add_argument("--replace-file", action="append", default=[], metavar="NOMBRE=RUTA", help="EXPERIMENTAL: reemplaza un archivo del filesystem (ver audio_swap.py); repetible")
    ap.add_argument("--music-pack", metavar="DIR", help="EXPERIMENTAL (solo --driver own): ver assemble.py")
    ap.add_argument("--templates", choices=["reference", "generated"], default="reference", help="generated = sin GDI donante, EXPERIMENTAL (arranque sin probar)")
    ap.add_argument("--lang", default="en", choices=["en", "es", "ja"], help="idioma del juego, solo con --templates generated")
    ap.add_argument("--no-freeplay", action="store_true", help="sin free play, solo con --templates generated")
    ap.add_argument("--no-build-loader", action="store_true", help="usa dreamcast/loader/build/1ST_READ.BIN tal como está")
    ap.add_argument("--keep-base", action="store_true", help="no borra la carpeta base intermedia")
    a = ap.parse_args()
    game = GAMES[a.game]
    if game.id != "kofxi":
        if a.driver != "megavolt" or a.replace_file or a.music_pack or a.keep_donor_volume:
            sys.exit("%s: --driver own, --replace-file, --music-pack y --keep-donor-volume son solo de KOF XI" % game.id)
        a.templates = "generated"
    out = Path(a.out)
    if out.exists() and any(out.iterdir()):
        sys.exit("--out existe y no está vacío")
    if not (HERE / "dc_conversion.json").exists():
        sys.exit("falta dc_conversion.json (viene con el repositorio; o: make dc-conversion REF=<carpeta del GDI de referencia>)")
    if a.templates == "reference" and not (HERE / "templates" / "track03_head.bin.xz").exists():
        sys.exit("faltan las plantillas: make dc-templates REF=<carpeta del GDI de referencia>, o TEMPLATES=generated (experimental)")
    loader = ROOT / "dreamcast" / "loader" / game.loader / "1ST_READ.BIN"
    if not a.no_build_loader:
        run(["bash", "-c", "source tools/kos/environ.sh >/dev/null 2>&1 && make -C dreamcast/loader GAME=%s clean all%s" % (game.id, " INTRO_TOGGLE=1" if a.music_pack else "")], cwd=ROOT)
    if not loader.exists():
        sys.exit("falta %s: compila el loader (source tools/kos/environ.sh && make -C dreamcast/loader)" % loader)
    base = ROOT / "build" / "gdi-from-rom" / "base"
    if base.exists():
        shutil.rmtree(base)
    cmd = [sys.executable, "-I", str(HERE / "assemble.py"), "--game", game.id, "--roms", a.roms, "--out", str(base)]
    cmd += ["--keep-donor-volume"] if a.keep_donor_volume else ["--volume", a.volume or game.volume]
    cmd += ["--driver", a.driver]
    if a.templates == "generated":
        gen = ROOT / "build" / "gdi-from-rom" / "templates-generated"
        run([sys.executable, "-I", str(HERE / "gen_templates.py"), "--game", game.id, "--roms", a.roms, "--out", str(gen), "--lang", a.lang] + (["--no-freeplay"] if a.no_freeplay else []))
        cmd += ["--templates", str(gen)]
    if a.music_pack:
        cmd += ["--music-pack", a.music_pack]
    for r in a.replace_file:
        cmd += ["--replace-file", r]
    run(cmd)
    run([sys.executable, "-I", str(ROOT / "dreamcast" / "loader" / "make_gdi.py"), "--game", game.id, "--src", str(base), "--out", str(out)]
        + (["--choice", str(game.coin_layout)] if a.no_freeplay and hasattr(game, "coin_layout") else []))
    if not a.keep_base:
        shutil.rmtree(base)
    print("\nGDI listo en", out)


if __name__ == "__main__":
    main()
