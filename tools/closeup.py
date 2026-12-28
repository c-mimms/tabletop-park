"""Look closely at one object. Both write out/shapes/NAME.close.png.

python3 tools/closeup.py NAME IMAGE[:VIEW]...      the game's pictures, enlarged, on a grid labelled in pixels
python3 tools/closeup.py NAME FRAME UP TURN...     our shape from any angle: UP in degrees, TURN in quarter turns (0 to 4)"""
import runpy
import sys

import numpy as np
from PIL import Image, ImageDraw

from shape import canvas, coloured, draw
from shapekit import ROOT, Shape

ZOOM, STEP, EDGE = 8, 8, 6


def pictures(name, wanted):
    shape = Shape(name)
    places = shape.places()
    colours = {(d[0], v + shape.data['direction'] & 3): d[4] for f in shape.data['frames'] for v, view in enumerate(f['views']) for d in view}
    cells = []
    for want in wanted:
        image, _, view = want.partition(':')
        key = next(k for k in places if k.split('/')[0] == image and (not view or k.endswith('/' + view)))
        view = int(key.split('/')[1])
        x, y = next(iter(places[key].values()))
        sx, sy, pixels = shape.sprites[image]
        left, top = x + sx - EDGE, y + sy - EDGE
        cell = np.full((pixels.shape[0] + 2 * EDGE, pixels.shape[1] + 2 * EDGE, 3), 90, np.uint8)
        yy, xx = np.nonzero(pixels)
        cell[yy + EDGE, xx + EDGE] = shape.palette[shape.colours[colours[image, view]][pixels[yy, xx]]]
        picture = Image.fromarray(cell.repeat(ZOOM, 0).repeat(ZOOM, 1))
        pen = ImageDraw.Draw(picture)
        for start, length, line in ((left, cell.shape[1], lambda p: (p, 0, p, picture.height)), (top, cell.shape[0], lambda p: (0, p, picture.width, p))):
            for v in range(-(-start // STEP) * STEP, start + length, STEP):
                at = line((v - start) * ZOOM)
                pen.line(at, fill=(130, 130, 130) if v else (255, 60, 60))
                pen.text((at[0] + 2, at[1] + 2), str(v), fill=(255, 255, 0))
        pen.text((40, 16), key, fill=(255, 255, 255))
        cells.append(picture)
    return cells


def angles(name, frame, up, turns):
    shape = runpy.run_path(f'{ROOT}/shapes/{name}.py')['shape'].compile()
    size, origin = canvas(shape, shape.data['frames'][0])
    zoom = max(2, min(5, 700 // size[0]))
    size, origin = [n * zoom for n in size], [n * zoom for n in origin]
    return [Image.fromarray(coloured(shape, draw(shape, shape.data['frames'][frame], t, up, size, origin, zoom)).astype(np.uint8)) for t in turns]


def main():
    name, rest = sys.argv[1], sys.argv[2:]
    if rest[0].isdigit():
        cells = angles(name, int(rest[0]), float(rest[1]), [float(t) for t in rest[2:]])
    else:
        cells = pictures(name, rest)
    across = min(len(cells), max(1, 1900 // max(c.width for c in cells)))
    width, height = max(c.width for c in cells), max(c.height for c in cells)
    sheet = Image.new('RGB', (width * across, height * -(-len(cells) // across)))
    for i, cell in enumerate(cells):
        sheet.paste(cell, (i % across * width, i // across * height))
    path = f'{ROOT}/out/shapes/{name}.close.png'
    sheet.save(path)
    print(path, sheet.size)


main()
