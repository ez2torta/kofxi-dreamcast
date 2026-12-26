#!/usr/bin/env python3
"""NVRAM inicial del juego (cola de track03): personajes desbloqueados, free play e idioma.

El port de Dreamcast no guarda la SRAM de Atomiswave: en cada arranque copia 0x3000 bytes de la cola de track03 a 0x8C004000
y el juego los lee como su SRAM de respaldo. Sin datos válidos (cola en ceros) el juego vuelve a los ajustes de fábrica:
sin free play y con los jefes bloqueados.

Base: nvram_unlocked.bin = primeros 0x3000 B de un save de Flycast con todo desbloqueado (kofxi.zip.nvmem.unlocked.spanish).
Registros que se cambian (cada uno: datos + CRC32 de 4 B + nombre; dos copias; el CRC32 es el estándar sobre el registro
entero con el campo del CRC en cero, como hace 0x8C0FD38A):
  SXA_CREDIT_CONF     0x120 y 0x148, 40 B, CRC en +0x14; byte 0 = GAME MODE (0 normal, 1 FREE PLAY)
  SXA_SYSTEM_SETTING  0x240 y 0x260, 32 B, CRC en +0x08; byte 1 = AREA, byte 2 = LANGUAGE (0 japonés, 1 inglés, 2 español)
Además, BUTTON SETTINGS: página 2 de los ajustes del juego (5 u16, función A..E -> SHOT n; RAM 0x8C189134, leída por 0x8C05B4F0
con la rutina de respaldo 0x8C0F4410, id 2), dos copias de 10 B en 0x2038 y 0x2042. Los ajustes del juego no llevan CRC propio: sus CRC32
(uno por copia) están en la cabecera de respaldo, también con dos copias de 96 B en 0x20 y 0x80 (magia 67 45 23 01, bandera por id en
+5+id, CRC de la copia 1 y 2 del id n en +0x0C+8n y +0x10+8n, CRC32 de los primeros 68 B en +0x44, contador en +0x48). Si el CRC de la
página no cuadra, el juego la descarta y vuelve a los botones de fábrica (0,3,1,4,2, escritos por 0x8C05B7E8), con LP<->LK y HP<->HK
cambiados respecto del readme del port. Aquí van en las dos copias los que usa la NVRAM del port de megavolt (3,0,4,1,2: su copia 1,
la que su cabecera marca como válida y más nueva), la asignación de su readme (X=LP, A=LK, Y=HP, B=HK) y sobre la que se armaron los
layouts del loader; y se recalculan los CRC en cada cabecera que tenga el id 2 activo.

NGBC usa la misma librería y el mismo registro SXA_CREDIT_CONF: de su NVRAM (../games/ngbc/nvram.bin, de ngbc-dreamcast, sin free play)
se cambian ese byte y BUTTON SETTINGS (copias en 0x202E y 0x2038, cabeceras con magia 0x05077250). En NGBC la página se lee así (medido en el juego): la posición es el botón
(B, Y, A, X, E) y el valor el golpe (0 HK, 1 LK, 3 HP, 4 LP, 2 E). El juego usa la copia 0,1,3,4,2 (A = puño fuerte e Y = patada débil, al
revés de lo que dice el loader); se pone 0,3,1,4,2, que es lo que trae la otra copia, en las dos. Su idioma no se toca.

  python3 -I nvram.py --lang en --out nvram.bin [--no-freeplay] [--game ngbc]
"""
import argparse, hashlib, struct, sys, zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE / "nvram_unlocked.bin"
BASE_SHA = "3bfe4ce0d5caf7397c12e4029ee342837214a1836f3891718f9737024dd897fb"
NGBC_BASE = HERE.parent / "games" / "ngbc" / "nvram.bin"
NGBC_SHA = "0c80b846274ac6bd3d362eb3e9e266895aab72d5111649722fa56d5775d1c047"
SIZE = 0x4000                       # la cola mide 8 sectores; el juego lee los primeros 0x3000
LANGS = {"ja": 0, "en": 1, "es": 2}
CREDIT = ((0x120, 0x148), 0x28, 0x14)
SYSTEM = ((0x240, 0x260), 0x20, 0x08)
BUTTONS_OFFS = (0x2038, 0x2042)
BUTTONS = bytes.fromhex("03000000040001000200")   # 3,0,4,1,2: copia 1 de la NVRAM de megavolt (la válida en su cabecera)
BUTTONS_ID = 2
HEADERS = (0x20, 0x80)
HEADER_MAGIC = 0x01234567          # bytes 67 45 23 01
NGBC_BUTTONS_OFFS = (0x202E, 0x2038)   # NGBC: la misma página, en otro sitio
NGBC_HEADER_MAGIC = 0x05077250
NGBC_BUTTONS = bytes.fromhex("00000300010004000200")   # 0,3,1,4,2: B=HK Y=HP A=LK X=LP C=E (medido en el juego)


def _crc(rec, crc_off):
    r = bytearray(rec)
    r[crc_off:crc_off + 4] = bytes(4)
    return zlib.crc32(bytes(r))


def _patch(buf, spec, byte, value):
    starts, size, crc_off = spec
    for s in starts:
        rec = buf[s:s + size]
        if struct.unpack_from("<I", rec, crc_off)[0] != _crc(rec, crc_off):
            raise ValueError("registro en 0x%X con CRC inválido: base inesperada" % s)
        buf[s + byte] = value
        struct.pack_into("<I", buf, s + crc_off, _crc(buf[s:s + size], crc_off))


def _header_ok(buf, h, magic=HEADER_MAGIC):
    return struct.unpack_from("<I", buf, h)[0] == magic and \
        struct.unpack_from("<I", buf, h + 0x44)[0] == zlib.crc32(bytes(buf[h:h + 0x44]))


def _set_game_page(buf, page_id, offs, data, magic=HEADER_MAGIC):
    """Escribe las dos copias de una página de ajustes del juego y sus CRC en las cabeceras de respaldo que la tienen activa."""
    for o in offs:
        buf[o:o + len(data)] = data
    done = 0
    for h in HEADERS:
        if not _header_ok(buf, h, magic):
            raise ValueError("cabecera de respaldo en 0x%X inválida: base inesperada" % h)
        if not buf[h + 5 + page_id]:
            continue
        for k, o in enumerate(offs):
            struct.pack_into("<I", buf, h + 0x0C + 8 * page_id + 4 * k, zlib.crc32(bytes(buf[o:o + len(data)])))
        struct.pack_into("<I", buf, h + 0x44, zlib.crc32(bytes(buf[h:h + 0x44])))
        done += 1
    if not done:
        raise ValueError("ninguna cabecera de respaldo tiene activa la página %d" % page_id)


def build(lang="en", freeplay=True, game="kofxi"):
    if game == "ngbc":
        buf = bytearray(NGBC_BASE.read_bytes())
        if hashlib.sha256(buf).hexdigest() != NGBC_SHA:
            raise SystemExit("la nvram.bin de NGBC es distinta de la esperada (SHA-256)")
        if lang != "en":
            raise SystemExit("NGBC: el idioma no se puede cambiar (solo en)")
        _patch(buf, CREDIT, 0, 1 if freeplay else 0)
        _set_game_page(buf, BUTTONS_ID, NGBC_BUTTONS_OFFS, NGBC_BUTTONS, NGBC_HEADER_MAGIC)
        return bytes(buf)
    base = BASE.read_bytes()
    if hashlib.sha256(base).hexdigest() != BASE_SHA:
        raise SystemExit("nvram_unlocked.bin distinto del esperado (SHA-256)")
    if lang not in LANGS:
        raise SystemExit("idioma desconocido: %s (ja, en, es)" % lang)
    buf = bytearray(base) + bytes(SIZE - len(base))
    _patch(buf, CREDIT, 0, 1 if freeplay else 0)
    _patch(buf, SYSTEM, 2, LANGS[lang])
    _set_game_page(buf, BUTTONS_ID, BUTTONS_OFFS, BUTTONS)
    return bytes(buf)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--lang", default="en", choices=sorted(LANGS))
    ap.add_argument("--no-freeplay", action="store_true")
    ap.add_argument("--game", default="kofxi", choices=["kofxi", "ngbc"])
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    Path(a.out).write_bytes(build(a.lang, not a.no_freeplay, a.game))
    print("NVRAM escrita en", a.out)
