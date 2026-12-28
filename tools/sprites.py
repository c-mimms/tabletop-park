"""Show every picture that the game draws for one object. Usage: python3 tools/sprites.py NAME [FRAME...]

Writes out/shapes/NAME.frames.png: the object put together, one row per view and one column per frame.
Writes out/shapes/NAME.sprites.png, each picture alone: each row is a view, each picture is on a grid whose lines are 16 pixels apart.
The red cross is the middle of the object's first tile at ground level. Prints where and by which tiles each is drawn."""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shapekit import ROOT, Shape

shape = Shape(sys.argv[1])
frames = shape.data['frames']
FLOOR = {f'g{n}' for n in [*range(22134, 22142), *range(22362, 22438)]}
print(shape.data['name'], '-', len(frames), 'frames')
rows, seen = [], {}
for v in range(4):
    row = []
    for n, frame in enumerate(frames):
        for image, x, y, sequence, colours, box in frame['views'][v - shape.data['direction'] & 3]:
            if (image, v) not in seen:
                seen[image, v] = [n, x, y, box, []]
                row.append((image, x, y, colours))
            if sequence not in seen[image, v][4]:
                seen[image, v][4].append(sequence)
    rows.append([r for r in row if r[0] not in FLOOR])
for (image, v), (n, x, y, box, sequences) in list(seen.items())[:160]:
    sx, sy, p = shape.sprites.get(image, (0, 0, np.zeros((0, 0))))
    print(f'view {v} {image:7} first in frame {n:3} at {x + sx},{y + sy} size {p.shape[1]}x{p.shape[0]} tiles {sequences} box {box}')


def sheet_of(rows, path):
    """Rows of cells, each cell a label and the pictures in it."""
    cells = [(x + shape.sprites[i][0], y + shape.sprites[i][1], shape.sprites[i][2].shape)
             for r in rows for _, c in r for i, x, y, _ in c if i in shape.sprites]
    left, top = min(c[0] for c in cells) - 6, min(c[1] for c in cells) - 14
    width, height = max(c[0] + c[2][1] for c in cells) + 6 - left, max(c[1] + c[2][0] for c in cells) + 6 - top
    sheet = np.full((height * len(rows), width * max(map(len, rows)), 3), 90, np.uint8)
    sheet[(np.arange(sheet.shape[0]) % height + top) % 16 == 0] = 105
    sheet[:, (np.arange(sheet.shape[1]) % width + left) % 16 == 0] = 105
    for r, row in enumerate(rows):
        for c, (_, cell) in enumerate(row):
            for image, x, y, colours in cell:
                if image not in shape.sprites:
                    continue
                sx, sy, pixels = shape.sprites[image]
                yy, xx = np.nonzero(pixels)
                at = yy + y + sy - top + r * height, xx + x + sx - left + c * width
                sheet[at] = shape.palette[shape.colours[colours][pixels[yy, xx]]]
            sheet[r * height - top + np.arange(-3, 4), c * width - left] = (255, 0, 0)
            sheet[r * height - top, c * width - left + np.arange(-3, 4)] = (255, 0, 0)
    picture = Image.fromarray(sheet)
    zoom = max(1, min(3, 1900 // picture.width))
    picture = picture.resize((picture.width * zoom, picture.height * zoom), 0)
    pen = ImageDraw.Draw(picture)
    for r, row in enumerate(rows):
        for c, (label, _) in enumerate(row):
            pen.text((c * width * zoom + 3, r * height * zoom + 1), label, fill=(255, 255, 0))
    os.makedirs(f'{ROOT}/out/shapes', exist_ok=True)
    picture.save(f'{ROOT}/out/shapes/{path}')
    print(f'{path}: grid cell {width}x{height}, middle at {-left},{-top}, enlarged {zoom} times')


chosen = [int(n) for n in sys.argv[2:]] or sorted({0, len(frames) // 3, 2 * len(frames) // 3})
sheet_of([[(f'v{i} {image}', [(image, x, y, colours)]) for image, x, y, colours in row[:16]] for i, row in enumerate(rows)],
         f'{sys.argv[1]}.sprites.png')
sheet_of([[(f'view {v} frame {n}', [(i, x, y, k) for i, x, y, _, k, _ in frames[n]['views'][v - shape.data['direction'] & 3]
                                    if i not in FLOOR]) for n in chosen] for v in range(4)], f'{sys.argv[1]}.frames.png')
