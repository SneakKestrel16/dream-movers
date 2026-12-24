"""Puts images side by side for a quick look: sheet.py out.png width in1 in2 ..."""

import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw


def main() -> None:
    out, width, *names = sys.argv[1:]
    cols = math.ceil(math.sqrt(len(names)))
    w = int(width) // cols
    tiles = []
    for name in names:
        img = Image.open(name).convert("RGB")
        img = img.resize((w, round(img.height * w / img.width)))
        ImageDraw.Draw(img).text((6, 4), Path(name).stem, fill="yellow", stroke_width=2, stroke_fill="black")
        tiles.append(img)
    h = max(t.height for t in tiles)
    sheet = Image.new("RGB", (cols * w, math.ceil(len(tiles) / cols) * h))
    for i, tile in enumerate(tiles):
        sheet.paste(tile, (i % cols * w, i // cols * h))
    sheet.save(out)


if __name__ == "__main__":
    main()
