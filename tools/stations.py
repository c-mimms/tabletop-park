"""Station platforms, fences, lights, piers and base plates as solid shapes under the game's own pictures.

stations.py            write shapes/track/stations.txt and print how well each picture is matched

Lengths are game units from the point the picture is painted at, as rotation 0 shows it. Every shape is described
for a track along x. The one along y is its mirror. A light has a front and a back picture. Rotation 0 shows one
and rotation 2 the other, so the panel it hangs on is also listed for rotation 2."""
from pathlib import Path

import numpy as np

import rct2
from supports import misfit, picture

ROOT = Path(__file__).resolve().parent.parent


def screen(p):
    return np.array([p[1] - p[0], (p[0] + p[1]) / 2 - p[2]])


def face(kind, corners, borrow=None):
    """BORROW is how far away, in game units, the pixels lie that this face shows instead of its own."""
    return kind, np.array(corners, float), None if borrow is None else screen(borrow)


def slab(x0, x1, y0, y1, z0, z1, top=True):
    ring = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    side = lambda a, b, borrow=None: face('s', [(*a, z0), (*b, z0), (*b, z1), (*a, z1)], borrow)
    out = [side(ring[1], ring[2]), side(ring[2], ring[3]),
           side(ring[3], ring[0], (x1 - x0, 0, 0)), side(ring[0], ring[1], (0, y1 - y0, 0)),
           face('s', [(*c, z0) for c in ring[::-1]], (0, 0, z1 - z0))]
    return out + ([face('s', [(*c, z1) for c in ring])] if top else [])


def across(x, y0, y1, z0, z1):
    """A panel across the track that faces the viewer."""
    return [face('c', [(x, y0, z0), (x, y1, z0), (x, y1, z1), (x, y0, z1)])]


def along(y, x0, x1, z0, z1):
    return [face('c', [(x1, y, z0), (x0, y, z0), (x0, y, z1), (x1, y, z1)])]


def both(panel):
    return panel + [(k, c[::-1], b) for k, c, b in panel]


def mirror(faces):
    return [(k, c[::-1][:, [1, 0, 2]], None if b is None else b * [-1, 1]) for k, c, b in faces]


def models():
    """First picture, which corner it is measured from, the shape, and the part that faces the viewer in rotation 2."""
    floor = slab(0, 32, 0, 8, 1, 2)
    fence, front = both(along(0, 0, 32, 2, 10)), both(along(1, 0, 32, 0, 8))
    end, light = both(across(0, 0, 8, 2, 10)), across(0, 0, 8, 2, 15)
    yield 22362, 1, floor, []
    yield 22364, 1, floor + fence, []
    yield 22366, 1, floor + fence + end, []
    yield 22368, 1, floor + end, []
    yield 22370, 1, front, []
    yield 22372, 1, front + both(across(32, -7, 1, 0, 8)), []
    yield 22375, 1, mirror(both(across(1, 1, 9, 0, 8))), []
    for first in (22376, 22378, 22384):
        yield first + 1, 1, mirror(across(1, 1, 9, 0, 13)), mirror(across(1, 1, 9, 0, 13))
    for first in (22380, 22382):
        yield first, 1, floor + fence + light, light
    for first in (22388, 22390):
        yield first, 1, floor + light, light
    behind = across(32, -7, 1, 0, 13)
    yield 22386, 1, front + behind, behind
    post = both(along(1, 12, 20, 8, 21))
    yield 22392, 1, front + post, []
    yield 22394, 1, front + post + both(across(32, -7, 1, 0, 8)), []
    yield 22396, 1, front + post + behind, behind
    boards = slab(0, 32, 0, 8, 0, 2)
    posts = lambda y: slab(0, 3, y, y + 3, 0, 4) + slab(29, 32, y, y + 3, 0, 4)
    yield 22404, 0, boards + posts(0), []
    yield 22406, 1, boards + posts(5), []
    yield 22408, 0, boards + posts(5) + fence, []
    yield 22410, 1, front, []
    yield 22412, 1, slab(0, 32, 4, 8, 1, 2), []
    yield 22414, 1, slab(0, 32, 0, 4, 1, 2) + fence, []
    yield 22416, 1, slab(0, 32, 0, 4, 1, 2), []
    for first, high in ((22426, 9), (22428, 7), (22430, 7)):
        plate = slab(0, 32, 0, 32, 1, 4, top=False)
        plate += [face('s', [(0, 0, 4), (32, 0, 4), (32, 24, 4), (0, 24, 4)]),
                  face('s', [(0, 24, 4), (32, 24, 4), (32, 32, 4), (0, 32, 4)], (0, -16, 0))]
        yield first, 0, plate + both(along(32, 0, 32, 4, high)) + both(along(0, 0, 32, 4, high)), []
    yield 22432, 0, slab(0, 32, 0, 32, 1, 4), []


def every():
    for image, corner, faces, behind in models():
        yield image, corner, faces, behind
        if image != 22432:
            yield image ^ 1, corner, mirror(faces), mirror(behind)


def main():
    images = rct2.load_g1(str(ROOT / 'originals/g1.dat'))
    lines = []
    for image, corner, faces, behind in every():
        missing, extra, *_ = misfit([c for _, c, _ in faces], lambda *where: picture(images.sprite(image), *where))
        print(f'{image} faces {len(faces)} missing {missing:.1%} too much {extra:.1%}')
        for rotation, part in ((0, faces), (2, behind)):
            if not part:
                continue
            lines.append('faces')
            for kind, corners, borrow in part:
                source = '-' if borrow is None else 's %g %g' % tuple(borrow)
                lines.append(f'{kind}{source} ' + ' '.join(f'{v:.4g}' for v in corners.reshape(-1)))
            lines.append(f'picture g{image} {rotation} {corner}')
    (ROOT / 'shapes/track/stations.txt').write_text('\n'.join(lines) + '\n')


if __name__ == '__main__':
    main()
