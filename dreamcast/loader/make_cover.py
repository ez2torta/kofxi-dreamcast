#!/usr/bin/env python3
"""Convierte la portada a cover.rgb565: SIZE*SIZE píxeles RGB565 little-endian, sin paleta ni dithering.

El original es 640x480 con barras blancas a los lados; se recorta el cuadrado central.
La imagen es del usuario y no se versiona (assets/ está en .gitignore).
"""
import struct, sys
from PIL import Image

SIZE = 224
src, out = sys.argv[1], sys.argv[2]
im = Image.open(src).convert("RGB")
w, h = im.size
side = h
x0 = (w - side) // 2 + 2          # el recuadro de la portada queda ~2 px a la derecha del centro
im = im.crop((x0 + 0, 0, x0 + side - 4, side - 4)).resize((SIZE, SIZE), Image.LANCZOS)
px = im.load()
blob = b"".join(struct.pack("<H", ((px[x, y][0] >> 3) << 11) | ((px[x, y][1] >> 2) << 5) | (px[x, y][2] >> 3))
                for y in range(SIZE) for x in range(SIZE))
assert len(blob) == SIZE * SIZE * 2
open(out, "wb").write(blob)
back = Image.new("RGB", (SIZE, SIZE))
for y in range(SIZE):
    for x in range(SIZE):
        v = struct.unpack_from("<H", blob, (y * SIZE + x) * 2)[0]
        back.putpixel((x, y), (((v >> 11) & 31) << 3, ((v >> 5) & 63) << 2, (v & 31) << 3))
back.save(out + ".preview.png")
print("cover:", len(blob), "B")
