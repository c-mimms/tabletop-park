"""One sheet for several cars: python3 tools/carsheets.py OUT.png NAME[:CAR[:each]]...

Each car has a row for its body, and one with its riders in it, or one for each picture with :each. Columns: from the side (heading 4), from the front (12),
from behind (28) and at 45 degrees (0 and 16). The grid is 4 pixels, and the red lines cross at (0, 0, 0)."""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shapekit import Shape

HEADINGS, ZOOM = (4, 12, 28, 0, 16), 6
tiles = []
for word in sys.argv[2:]:
    name, car, each, *_ = word.split(':') + ['', '']
    shape = Shape(name)
    found = shape.data['headings'][int(car or 0)]
    layers = [[n] for n in range(found['rows'] + 1)] if each else [[0]] + ([list(range(found['rows'] + 1))] if found['rows'] else [])
    boxes = [(x, y, x + p.shape[1], y + p.shape[0]) for h in HEADINGS for i in found['pictures'][h] if i in shape.sprites
             for x, y, p in [shape.sprites[i]]]
    low, high = np.min(boxes, 0)[:2] - 2, np.max(boxes, 0)[2:] + 2
    for rows in layers:
        line = []
        for h in HEADINGS:
            w, t = high - low
            rgb = np.full((t, w, 3), 60, np.uint8)
            for row in rows:
                image = found['pictures'][h][row] if row < len(found['pictures'][h]) else None
                if image in shape.sprites:
                    x, y, p = shape.sprites[image]
                    at = rgb[y - low[1]:, x - low[0]:][:p.shape[0], :p.shape[1]]
                    at[p > 0] = shape.palette[shape.colours[row][p[p > 0]]]
            tile = Image.fromarray(rgb).resize((w * ZOOM, t * ZOOM), 0)
            draw = ImageDraw.Draw(tile)
            for axis in (0, 1):
                for n in range(int(np.ceil(low[axis] / 4)) * 4, high[axis], 4):
                    p = (n - low[axis]) * ZOOM
                    ends = [(p, 0), (p, tile.height)] if axis == 0 else [(0, p), (tile.width, p)]
                    draw.line(ends, (255, 0, 0) if n == 0 else (95, 95, 95))
            line.append(tile)
        tiles.append((f'{name.split(".")[-1]}:{car or 0}', line))
wide = max(sum(t.width + 6 for t in line) for _, line in tiles)
sheet = Image.new('RGB', (wide, sum(line[0].height + 16 for _, line in tiles)))
draw, y = ImageDraw.Draw(sheet), 0
for title, line in tiles:
    draw.text((2, y + 2), title, (255, 255, 255))
    x = 0
    for t in line:
        sheet.paste(t, (x, y + 14))
        x += t.width + 6
    y += line[0].height + 16
sheet.save(sys.argv[1])
print(sheet.size)
