"""Show a ride's cars at 16 headings. Usage: python3 tools/carsheet.py NAME OUT.png [ZOOM]

Two rows for each car type: empty, then with riders. The grid lines are 16 pixels apart; the red cross is the car's position."""
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shapekit import Shape

shape, zoom = Shape(sys.argv[1]), int(sys.argv[3]) if len(sys.argv) > 3 else 3
W, H, X, Y = 72, 64, 36, 40
rows = []
for car in shape.data['headings']:
    for riders in range(2 if car['rows'] else 1):
        row = np.full((H, W * 8, 3), 90, np.uint8)
        rows += [row, row.copy()]
        for n, heading in enumerate(range(0, 32, 2)):
            cell = rows[-2 + n // 8][:, n % 8 * W:(n % 8 + 1) * W]
            cell[Y % 16::16] = cell[:, X % 16::16] = 105
            for layer, image in enumerate(car['pictures'][heading][:None if riders else 1]):
                if image not in shape.sprites:
                    continue
                sx, sy, p = shape.sprites[image]
                y, x = np.nonzero(p)
                keep = (y + Y + sy >= 0) & (y + Y + sy < H) & (x + X + sx >= 0) & (x + X + sx < W)
                y, x = y[keep], x[keep]
                cell[y + Y + sy, x + X + sx] = shape.palette[shape.colours[layer][p[y, x]]]
            cell[Y, X - 2:X + 3] = cell[Y - 2:Y + 3, X] = (255, 0, 0)
picture = Image.fromarray(np.concatenate(rows))
picture.resize((picture.width * zoom, picture.height * zoom), 0).save(sys.argv[2])
