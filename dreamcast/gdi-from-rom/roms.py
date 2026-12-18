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


def is_kofxi_fmem(dec):
    """True si `dec` parece el programa descifrado de KOF XI (cabecera Atomiswave), original o hackeado."""
    return (len(dec) >= 0x80 and
            bytes(dec[0:16]).startswith(b"SYSTEM_X_APP") and
            bytes(dec[16:48]).startswith(b"SNK-PLAYMORE") and
            bytes(dec[48:80]).startswith(b"THE KING OF FIGHTERS XI"))


def _hack_cached(cache, spec, enc_sha):
    """Busca en caché una fmem1 hackeada ya descifrada para este cifrado; comprueba su SHA-256 por el nombre."""
    if not cache:
        return None
    for p in cache.glob("%s.hack-%s-*.dec" % (spec.name, enc_sha)):
        d = p.read_bytes()
        want = p.name[:-4].split("-")[-1]
        if sha(d) == want and is_kofxi_fmem(d):
            return d
    return None


def decrypt_set(roms_dir, cache_dir=None, log=print):
    """Devuelve {nombre: bytes descifrados}. SystemExit con un mensaje claro si falta o difiere algún archivo.

    Las mask ROM deben ser las originales. La fmem1 puede ser la original o una hackeada (por ejemplo Mad Gear):
    se descifra y se comprueba su cabecera de KOF XI; la conversión luego verifica las zonas que parchea.
    """
    roms_dir = Path(roms_dir)
    cache = Path(cache_dir) if cache_dir else None
    if cache:
        cache.mkdir(parents=True, exist_ok=True)
    crypto = AWCrypto(KOFXI_KEY)
    out = {}
    for spec in KOFXI_ROM_FILES:
        want = spec.decrypted_sha256
        cached = cache / (spec.name + ".dec") if cache else None
        p = roms_dir / spec.name
        enc = p.read_bytes() if p.exists() else None
        if enc is not None and len(enc) != spec.size:
            raise SystemExit("%s: no es la ROM original esperada (tamaño o SHA-256 distinto)" % spec.name)
        enc_sha = sha(enc) if enc is not None else None

        if enc_sha == spec.sha256:
            # ROM original: usa la caché normal si coincide; si no, descifra.
            if cached and cached.exists():
                d = cached.read_bytes()
                if sha(d) == want:
                    out[spec.name] = d
                    log("  %s: caché OK" % spec.name)
                    continue
            log("  %s: descifrando (%d MiB)..." % (spec.name, spec.size >> 20))
            d = crypto.decrypt_buffer(enc, spec.offset // 2)
            if sha(d) != want:
                raise SystemExit("%s: el resultado descifrado no coincide con el SHA-256 esperado" % spec.name)
            if cached:
                cached.write_bytes(d)
            out[spec.name] = d
            continue

        if enc is not None and spec.name == FMEM:
            # fmem1 hackeada (p. ej. Mad Gear): SHA-256 cifrado distinto del original.
            d = _hack_cached(cache, spec, enc_sha)
            if d is not None:
                out[spec.name] = d
                log("  %s: hack en caché OK" % spec.name)
                continue
            log("  %s: ROM hackeada, descifrando (%d MiB)..." % (spec.name, spec.size >> 20))
            d = crypto.decrypt_buffer(enc, spec.offset // 2)
            if not is_kofxi_fmem(d):
                raise SystemExit("%s: no es la ROM original ni una hackeada de KOF XI (cabecera desconocida)" % spec.name)
            if cache:
                (cache / ("%s.hack-%s-%s.dec" % (spec.name, enc_sha, sha(d)))).write_bytes(d)
            out[spec.name] = d
            continue

        if enc is None:
            # Sin archivo: permite usar la caché normal de una ROM original ya descifrada.
            if cached and cached.exists():
                d = cached.read_bytes()
                if sha(d) == want:
                    out[spec.name] = d
                    log("  %s: caché OK" % spec.name)
                    continue
            raise SystemExit("falta la ROM %s en %s" % (spec.name, roms_dir))
        raise SystemExit("%s: no es la ROM original esperada (tamaño o SHA-256 distinto)" % spec.name)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--roms", required=True)
    ap.add_argument("--cache", default=str(ROOT / "build" / "gdi-from-rom" / "cache"))
    a = ap.parse_args()
    s = decrypt_set(a.roms, a.cache)
    print("OK: %d archivos descifrados y verificados" % len(s))
