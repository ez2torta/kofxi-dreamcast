#!/usr/bin/env python3
"""Descifra el set de ROM de Atomiswave de KOF XI (EPR + 7 mask-ROM) y verifica cada archivo por SHA-256.

Usa src/aw_crypto.py (puerto de Flycast/MAME, clave 0xD3) y la lista de ROM con sus SHA-256 de src/kofxi_tool.py.
Se verifica la ROM cifrada **antes** de descifrar y el resultado **después**; el resultado se guarda en una caché
(por defecto build/gdi-from-rom/cache) para no repetir el minuto de cálculo.

  python3 -I roms.py --roms roms [--cache build/gdi-from-rom/cache]
"""
import argparse, hashlib, sys, os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from aw_crypto import AWCrypto          # noqa: E402
from kofxi_tool import KOFXI_ROM_FILES, KOFXI_KEY    # noqa: E402

FMEM = "ax3201p01.fmem1"
MROMS = [s.name for s in KOFXI_ROM_FILES if ".mrom" in s.name]     # mrom1..7, en orden


def sha(b):
    return hashlib.sha256(bytes(b)).hexdigest()


def decrypt_set(roms_dir, cache_dir=None, log=print):
    """Devuelve {nombre: bytes descifrados}. SystemExit con un mensaje claro si falta o difiere algún archivo."""
    roms_dir = Path(roms_dir)
    cache = Path(cache_dir) if cache_dir else None
    if cache:
        cache.mkdir(parents=True, exist_ok=True)
    crypto = AWCrypto(KOFXI_KEY)
    out = {}
    for spec in KOFXI_ROM_FILES:
        want = spec.decrypted_sha256
        cached = cache / (spec.name + ".dec") if cache else None
        if cached and cached.exists():
            d = cached.read_bytes()
            if sha(d) == want:
                out[spec.name] = d
                log("  %s: caché OK" % spec.name)
                continue
        p = roms_dir / spec.name
        if not p.exists():
            raise SystemExit("falta la ROM %s en %s" % (spec.name, roms_dir))
        enc = p.read_bytes()
        if len(enc) != spec.size or sha(enc) != spec.sha256:
            raise SystemExit("%s: no es la ROM original esperada (tamaño o SHA-256 distinto)" % spec.name)
        log("  %s: descifrando (%d MiB)..." % (spec.name, spec.size >> 20))
        d = crypto.decrypt_buffer(enc, spec.offset // 2)
        if sha(d) != want:
            raise SystemExit("%s: el resultado descifrado no coincide con el SHA-256 esperado" % spec.name)
        if cached:
            cached.write_bytes(d)
        out[spec.name] = d
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--roms", required=True)
    ap.add_argument("--cache", default=str(ROOT / "build" / "gdi-from-rom" / "cache"))
    a = ap.parse_args()
    s = decrypt_set(a.roms, a.cache)
    print("OK: %d archivos descifrados y verificados" % len(s))
