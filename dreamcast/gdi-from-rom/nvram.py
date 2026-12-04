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
Además, BUTTON SETTINGS: página 2 de los ajustes del juego (5 u16, función A..E -> SHOT n; RAM 0x8C189134, leída y escrita por
0x8C05B4F0/0x8C05B5A4), dos copias en 0x2038 y 0x2042, sin CRC. La base trae los valores de fábrica (0,3,1,4,2, escritos por
0x8C05B7E8); aquí van los de la NVRAM del port de megavolt, la asignación que recomienda su readme (X=LP, A=LK, Y=HP, B=HK) y
sobre la que se armaron los layouts del loader. Con los de fábrica, LP y LK quedan cambiados.

  python3 -I nvram.py --lang en --out nvram.bin [--no-freeplay]
"""
import argparse, hashlib, struct, sys, zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE / "nvram_unlocked.bin"
BASE_SHA = "3bfe4ce0d5caf7397c12e4029ee342837214a1836f3891718f9737024dd897fb"
SIZE = 0x4000                       # la cola mide 8 sectores; el juego lee los primeros 0x3000
LANGS = {"ja": 0, "en": 1, "es": 2}
CREDIT = ((0x120, 0x148), 0x28, 0x14)
SYSTEM = ((0x240, 0x260), 0x20, 0x08)
BUTTONS_OFF = 0x2038
BUTTONS = bytes.fromhex("0300000004000100020002000000030001000400")   # dos copias de 10 B, tal como en la NVRAM de megavolt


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


def build(lang="en", freeplay=True):
    base = BASE.read_bytes()
    if hashlib.sha256(base).hexdigest() != BASE_SHA:
        raise SystemExit("nvram_unlocked.bin distinto del esperado (SHA-256)")
    if lang not in LANGS:
        raise SystemExit("idioma desconocido: %s (ja, en, es)" % lang)
    buf = bytearray(base) + bytes(SIZE - len(base))
    _patch(buf, CREDIT, 0, 1 if freeplay else 0)
    _patch(buf, SYSTEM, 2, LANGS[lang])
    buf[BUTTONS_OFF:BUTTONS_OFF + len(BUTTONS)] = BUTTONS
    return bytes(buf)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--lang", default="en", choices=sorted(LANGS))
    ap.add_argument("--no-freeplay", action="store_true")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    Path(a.out).write_bytes(build(a.lang, not a.no_freeplay))
    print("NVRAM escrita en", a.out)
