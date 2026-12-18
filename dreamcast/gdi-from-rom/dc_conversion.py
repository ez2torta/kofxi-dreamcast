#!/usr/bin/env python3
"""Conversión del programa de Atomiswave (fmem1 descifrado) al de Dreamcast: 29 zonas, 1183 B.

Esas zonas (entrada Maple, acceso al GD-ROM, literales) las escribió **megavolt** (dreamcast-talk.com) para su port de KOF XI a Dreamcast;
aquí solo se capturan como datos, ver NOTICE.md en esta carpeta.

  python3 -I dc_conversion.py extract --fmem1-dec X.fmem1.dec --track04 <track04 original> --out dc_conversion.json   # una sola vez
  python3 -I dc_conversion.py apply   --fmem1-dec X.fmem1.dec --out track04.iso                                     # genera el track04
  python3 -I dc_conversion.py check   --fmem1-dec X.fmem1.dec

Cada zona guarda los bytes AW esperados y los bytes DC; `apply` comprueba TODOS los esperados antes de escribir y, si alguno no coincide
(otra revisión de la ROM), no escribe nada. Una ROM hackeada (por ejemplo Mad Gear) se acepta si conserva la cabecera de KOF XI y en cada
zona tiene los bytes AW o ya los DC; sus cambios fuera de las zonas se conservan. El original se sigue comprobando con el SHA-256 del
track04 de referencia.
"""
import argparse, hashlib, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TABLE = HERE / "dc_conversion.json"
LOAD_BASE = 0x8C010000
FMEM_SKIP = 0x100            # track04[off] = fmem1_dec[off + 0x100]
PAYLOAD = 1189920
TRACK04_LEN = 1191936        # payload + 2016 bytes de ceros
GAP = 8                      # zonas separadas por <= GAP bytes iguales se unen
REF_SHA = "93c36dae070118d1f541d06778e0c70ac6e6589efe4bb78c3bd2224287b1c609"    # track04 del port de referencia
MISSING = ("falta dc_conversion.json (la conversión de megavolt viene con el repositorio). Restáurala o genérala desde tu copia del port: "
           "make dc-conversion REF=<carpeta del GDI de referencia>")
GAME_HEAD = bytes.fromhex("02d20293322203a00900ff001c815fa0")     # primeros 16 B del track04; main.c los verifica


def sha(b):
    return hashlib.sha256(bytes(b)).hexdigest()


def is_kofxi_fmem(dec):
    """True si `dec` parece el programa descifrado de KOF XI (cabecera Atomiswave), original o hackeado."""
    return (len(dec) >= 0x80 and
            bytes(dec[0:16]).startswith(b"SYSTEM_X_APP") and
            bytes(dec[16:48]).startswith(b"SNK-PLAYMORE") and
            bytes(dec[48:80]).startswith(b"THE KING OF FIGHTERS XI"))


def extract(fmem_dec, track04):
    if len(track04) != TRACK04_LEN or any(track04[PAYLOAD:]):
        raise SystemExit("track04: largo o cola inesperados")
    aw = fmem_dec[FMEM_SKIP:FMEM_SKIP + PAYLOAD]
    diff = [i for i in range(PAYLOAD) if aw[i] != track04[i]]
    runs, s, e = [], None, None
    for i in diff:
        if s is None or i > e + GAP + 1:
            if s is not None:
                runs.append((s, e))
            s = i
        e = i
    runs.append((s, e))
    return {
        "what": "conversión AW -> DC del programa de KOF XI (autor: megavolt, dreamcast-talk.com)",
        "fmem1_dec_sha256": sha(fmem_dec),
        "track04_sha256": sha(track04),
        "payload": PAYLOAD, "track04_len": TRACK04_LEN, "fmem_skip": FMEM_SKIP,
        "zones": [{"addr": "0x%08X" % (LOAD_BASE + s), "aw": aw[s:e + 1].hex(), "dc": track04[s:e + 1].hex()} for s, e in runs],
    }


def load_table():
    if not TABLE.exists():
        raise SystemExit(MISSING)
    return json.loads(TABLE.read_text())


def build_track04(fmem_dec, table=None):
    """Devuelve el track04 de Dreamcast (bytes) o lanza ValueError sin escribir nada."""
    t = table or load_table()
    original = sha(fmem_dec) == t["fmem1_dec_sha256"]
    if not original and not is_kofxi_fmem(fmem_dec):
        raise ValueError("fmem1 descifrado desconocido: no es el programa de KOF XI (cabecera distinta)")
    if len(fmem_dec) < t["fmem_skip"] + t["payload"]:
        raise ValueError("fmem1 demasiado corto")
    img = bytearray(fmem_dec[t["fmem_skip"]:t["fmem_skip"] + t["payload"]])
    for z in t["zones"]:
        o = int(z["addr"], 16) - LOAD_BASE
        aw, dc = bytes.fromhex(z["aw"]), bytes.fromhex(z["dc"])
        got = bytes(img[o:o + len(aw)])
        if got != aw and got != dc:
            raise ValueError("zona %s: bytes AW inesperados (¿ROM hackeada incompatible con la conversión?)" % z["addr"])
    for z in t["zones"]:
        o = int(z["addr"], 16) - LOAD_BASE
        dc = bytes.fromhex(z["dc"])
        img[o:o + len(dc)] = dc
    img += bytes(t["track04_len"] - len(img))
    if not original:
        if bytes(img[:len(GAME_HEAD)]) != GAME_HEAD:
            raise ValueError("el juego hackeado no conserva la cabecera de arranque que espera el loader")
        return bytes(img)
    if sha(img) != t["track04_sha256"]:
        raise ValueError("el track04 generado no coincide con el SHA-256 de referencia")
    return bytes(img)


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["extract", "apply", "check"])
    ap.add_argument("--fmem1-dec", required=True)
    ap.add_argument("--track04")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    fm = Path(a.fmem1_dec).read_bytes()
    if a.cmd == "extract":
        ref = Path(a.track04).read_bytes()
        if sha(ref) != REF_SHA:
            raise SystemExit("ese track04 no es el de referencia (SHA-256 %s, se esperaba %s): ¿tiene parches?" % (sha(ref)[:16], REF_SHA[:16]))
        t = extract(fm, ref)
        Path(a.out).write_text(json.dumps(t, indent=1) + "\n")
        print("escrito %s: %d zonas, %d B" % (a.out, len(t["zones"]), sum(len(z["dc"]) // 2 for z in t["zones"])))
        return 0
    img = build_track04(fm)
    if a.cmd == "apply":
        Path(a.out).write_bytes(img)
        print("track04 escrito: %s (%d B, SHA-256 %s)" % (a.out, len(img), sha(img)[:16]))
    else:
        print("OK: track04 reproducido (SHA-256 %s)" % sha(img)[:16])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
