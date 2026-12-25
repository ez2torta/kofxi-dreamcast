#!/usr/bin/env python3
"""Descifra el set de ROM de Atomiswave de KOF XI (EPR + 7 mask-ROM) y verifica cada archivo por SHA-256.

Usa src/aw_crypto.py (puerto de Flycast/MAME, clave 0xD3) y la lista de ROM con sus SHA-256 de src/kofxi_tool.py.
Se verifica la ROM cifrada **antes** de descifrar y el resultado **después**; el resultado se guarda en una caché
(por defecto build/gdi-from-rom/cache) para no repetir el minuto de cálculo.

  python3 -I roms.py --roms roms [--game ngbc] [--cache build/gdi-from-rom/cache]

NGBC: las ROM se buscan por tamaño y SHA-256, sueltas o dentro de cualquier .zip de la carpeta; el nombre no importa (hay sets donde el
programa se llama ax3301en_p01.fmem1).
"""
import argparse, array, contextlib, hashlib, io, sys, os, zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "dreamcast" / "games"))
from aw_crypto import AWCrypto          # noqa: E402
from kofxi_tool import KOFXI_ROM_FILES, KOFXI_KEY    # noqa: E402
from registry import recipe             # noqa: E402

FMEM = "ax3201p01.fmem1"
MROMS = [s.name for s in KOFXI_ROM_FILES if ".mrom" in s.name]     # mrom1..7, en orden


def sha(b):
    return hashlib.sha256(bytes(b)).hexdigest()


def _decrypt_fast(key, data):
    """Como AWCrypto.decrypt_buffer desde la palabra 0, con las cuatro S-box en una tabla (más rápido)."""
    with contextlib.redirect_stdout(io.StringIO()):         # AWCrypto avisa en cada proceso
        c = AWCrypto(key)
    sb = array.array("H", ((c._S3[x >> 13] << 13 | c._S2[x >> 9 & 15] << 9 | c._S1[x >> 5 & 15] << 5 | c._S0[x & 31]) ^ c._xor_val
                           for x in range(65536)))
    text, addr, ws = c._text_swap_lut, c._addr_xor_lut, array.array("H")
    ws.frombytes(data)
    out = array.array("H")
    for i in range(0, len(ws), 65536):
        out.extend([sb[text[v] ^ a] for v, a in zip(ws[i:i + 65536], addr)])
    return out.tobytes()


def _candidates(roms_dir, sizes):
    """(nombre, función que lee) de los archivos y miembros de .zip con el tamaño de alguna ROM."""
    for p in sorted(p for p in Path(roms_dir).iterdir() if p.is_file()):
        if zipfile.is_zipfile(p):
            with zipfile.ZipFile(p) as z:
                for i in z.infolist():
                    if i.file_size in sizes:
                        yield "%s: %s" % (p.name, i.filename), lambda z=z, i=i: z.read(i)
        elif p.stat().st_size in sizes:
            yield p.name, p.read_bytes


def decrypt_ngbc(roms_dir, cache_dir=None, log=print):
    """Set de NGBC: {"fmem": programa descifrado, "mroms": [mrom1..7 descifradas]}. SystemExit si falta alguna ROM."""
    r = recipe()
    want = {h: n for n, h in r["roms"].items()}
    cache = Path(cache_dir) if cache_dir else None
    out = {}
    if cache:           # la caché lleva el SHA-256 del contenido en el nombre
        cache.mkdir(parents=True, exist_ok=True)
        for n in r["roms"]:
            for p in cache.glob(n + ".*.dec"):
                d = p.read_bytes()
                if sha(d) == p.name.split(".")[-2]:
                    out[n] = d
                    log("  %s: caché OK" % n)
                    break
    if len(out) < len(want):
        if not Path(roms_dir).is_dir():
            raise SystemExit("no existe la carpeta de ROM %s" % roms_dir)
        jobs = {}
        with ProcessPoolExecutor(max(1, min(3, (os.cpu_count() or 2) - 1))) as pool:
            for name, read in _candidates(roms_dir, {0x800000, 0x2000000}):
                enc = read()
                n = want.get(sha(enc))
                if not n or n in out or n in jobs:
                    continue
                log("  %s: descifrando (%d MiB)..." % (name, len(enc) >> 20))
                jobs[n] = pool.submit(_decrypt_fast, r["chave"], enc)
            for n, j in jobs.items():
                out[n] = j.result()
                if cache:
                    (cache / ("%s.%s.dec" % (n, sha(out[n])))).write_bytes(out[n])
    missing = [n for n in r["roms"] if n not in out]
    if missing:
        raise SystemExit("faltan ROM de NGBC en %s (se buscan por SHA-256): %s" % (roms_dir, ", ".join(missing)))
    names = list(r["roms"])
    return {"fmem": out[names[0]], "mroms": [out[n] for n in names[1:]]}


def decrypt_game(game, roms_dir, cache_dir=None, log=print):
    """Lo mismo para cualquier juego: {"fmem": ..., "mroms": [...]}."""
    if game == "ngbc":
        return decrypt_ngbc(roms_dir, cache_dir, log)
    d = decrypt_set(roms_dir, cache_dir, log)
    return {"fmem": d[FMEM], "mroms": [d[n] for n in MROMS]}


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
    ap.add_argument("--game", default="kofxi", choices=["kofxi", "ngbc"])
    a = ap.parse_args()
    s = decrypt_game(a.game, a.roms, a.cache)
    print("OK: %d archivos descifrados y verificados" % (1 + len(s["mroms"])))
