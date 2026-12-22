#!/usr/bin/env python3
"""Make hosts/presto/fonts_presto.py: DejaVu Sans as PicoGraphics bitmap fonts.

    python3 tools/make_presto_fonts.py [path/to/DejaVuSans.ttf]

Pimoroni's v2 firmware has only three bitmap fonts (6, 8 and 14 pixels), so text in the
game's sizes would be too small or too wide. PicoGraphics.set_font() also takes a buffer
laid out as its C struct font_t: height, widest, 105 widths (ASCII from the space, then
nine others), then for each character `widest` columns of two bytes (when taller than 8),
the high byte first, bit 0 at the top; then the accents (all blank here). Needs Pillow.
DejaVu fonts may be used, changed and passed on freely (their licence: dejavu-fonts.github.io).
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "hosts", "presto", "fonts_presto.py")
TTF = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
SIZES = (9, 10, 12, 13, 15)
CHARS = [chr(c) for c in range(32, 128)] + list("\u00c6\u00de\u00df\u00e6\u00fe\u00a3\u00a5\u00a9\u00b0")
ACCENTS = 11                # more than unicode_sorta.hpp has: each `widest` + 2 bytes, blank


def make(ttf, px):
    font = ImageFont.truetype(ttf, px)
    top = font.getbbox("Hl", anchor="ls")[1]            # the capitals' top above the baseline
    height = min(16, max(9, font.getbbox("gjpqy", anchor="ls")[3] - top))
    cols = []
    for ch in CHARS:
        w = 0 if ch == "\x7f" else max(1, round(font.getlength(ch)))
        im = Image.new("1", (w + 2, height), 0)
        if w:
            ImageDraw.Draw(im).text((0, -top), ch, font=font, fill=1, anchor="ls")
        p = im.load()
        cols.append([sum(1 << y for y in range(height) if p[x, y]) for x in range(w)])
    widest = max(len(c) for c in cols)
    out = bytearray([height, widest]) + bytes(len(c) for c in cols)
    for c in cols:
        for x in range(widest):
            v = c[x] if x < len(c) else 0
            out += bytes((v >> 8, v & 255))
    return bytes(out + bytes(ACCENTS * (widest + 2)))


def main():
    ttf = sys.argv[1] if len(sys.argv) > 1 else TTF
    lines = ['"""DejaVu Sans as PicoGraphics bitmap fonts: made by tools/make_presto_fonts.py.',
             'FONTS: {pixels: font}, for PicoGraphics.set_font(). DejaVu\'s licence lets it be',
             'changed and passed on (dejavu-fonts.github.io). Don\'t edit."""', "", "FONTS = {"]
    for px in SIZES:
        data = make(ttf, px)
        lines.append("    %d: (" % px)
        for i in range(0, len(data), 24):
            lines.append("        b\"%s\"" % "".join("\\x%02x" % b for b in data[i:i + 24]))
        lines.append("    ),")
    lines.append("}")
    with open(OUT, "w") as f:
        f.write("\n".join(lines) + "\n")
    print("wrote", OUT, os.path.getsize(OUT), "bytes")


if __name__ == "__main__":
    main()
