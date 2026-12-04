#!/usr/bin/env python3
"""Renderiza las llamadas gráficas de test_menu_preview y comprueba que nada se sale de 640x480.

Uso: gcc -o /tmp/prev dreamcast/loader/test_menu_preview.c && python3 -I preview_menu.py /tmp/prev <modo> out.png [cover.rgb565]
La fuente es una aproximación (DejaVu Sans Mono, 12 px de avance): la geometría es la real, el trazo no.
"""
import struct, subprocess, sys
from PIL import Image, ImageDraw, ImageFont

exe, mode, out = sys.argv[1:4]
cover = sys.argv[4] if len(sys.argv) > 4 else None
def rgb(v): return (((v >> 11) & 31) << 3, ((v >> 5) & 63) << 2, (v & 31) << 3)
img = Image.new("RGB", (640, 480)); d = ImageDraw.Draw(img)
if cover:
    raw = open(cover, "rb").read(); c = Image.new("RGB", (224, 224))
    for i in range(224 * 224):
        c.putpixel((i % 224, i // 224), rgb(struct.unpack_from("<H", raw, i * 2)[0]))
    img.paste(c, (16, 246))
font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 20)
bad = []
for line in subprocess.check_output([exe, mode], text=True).splitlines():
    if line.startswith("R "):
        _, x, y, w, h, col = line.split(); x, y, w, h = map(int, (x, y, w, h))
        if x < 0 or y < 0 or x + w > 640 or y + h > 480: bad.append(line)
        d.rectangle([x, y, x + w - 1, y + h - 1], fill=rgb(int(col)))
    else:
        _, x, y, fg, bg, s = line.split(" ", 5); x, y = int(x), int(y)
        if x < 0 or y < 0 or x + 12 * len(s) > 640 or y + 24 > 480: bad.append(line)
        for i, ch in enumerate(s):
            d.rectangle([x + 12 * i, y, x + 12 * i + 11, y + 23], fill=rgb(int(bg)))
            d.text((x + 12 * i, y + 1), ch, font=font, fill=rgb(int(fg)))
img.save(out)
print("fuera de pantalla:", bad or "nada")
