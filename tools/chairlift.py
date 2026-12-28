"""The chairlift's stations, pylons, pulley arms, corner frames and wheels, under the game's own pictures.

chairlift.py           write shapes/track/lift.txt and print how well each picture is matched

A model is built for a track that heads along -x, from the middle of its tile, in game units. Its four pictures are
the ones the game shows for directions 0 to 3. Each direction is compiled on its own, since the same picture shows
another side of the ride once the viewer has walked round it."""
import numpy as np

import rct2
from shapekit import ROOT, Parts, Shape, on_screen, quarter
from stations import face, mirror, slab
from supports import misfit, picture

CABLE, SIDE = 29.5, 9
RISE = 8


class Shared(Shape):
    """Shared game pictures in place of the ones of an object."""

    def __init__(self, images):
        self.images, self.pictures, self.sprites = images, {}, {}

    def places(self):
        return {key: {0: (0, -16)} for key in self.pictures}

    def add(self, numbers, parts):
        for view, n in enumerate(numbers):
            s = self.images.sprite(n)
            self.sprites[f'g{n}'] = s.x, s.y, np.where(s.mask, s.pixels, 0)
            self.picture(f'g{n}', view, parts)


class Turned:
    """Builds parts as if the track headed along -x, then turns them to the direction."""

    def __init__(self, direction):
        self.parts, self.direction = Parts(underside=True), direction

    def hull(self, points, cut=False):
        self.parts.hull(quarter(points, self.direction), cut=cut)

    def box(self, x0, x1, y0, y1, z0, z1):
        self.hull([(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)])


def arms(climb):
    """Two rows of pulleys that carry the cables over a pylon, and the frame between them."""
    def build(b):
        steps = np.linspace(16.5, -16.5, 9)
        z = np.array([CABLE + climb((16 - x) / 32) for x in steps])
        for x0, x1, a, c in zip(steps, steps[1:], z, z[1:]):
            for side in (-1, 1):
                for near, far, low, high in ((7, 8.6, 0, 2), (8.6, 10.6, -2, 2)):
                    b.hull([(x, side * y, h + u) for x, h in ((x0, a), (x1, c)) for y in (near, far) for u in (low, high)])
        at = lambda x: CABLE + climb((16 - x) / 32)
        for x in (-6, 6):
            b.hull([(e, y, at(e) + u) for e in (x - 1, x + 1) for y in (-7, 7) for u in (0, 2)])
        b.hull([(x, y, at(x) + u) for x in (-5, 5) for y in (-4, 4) for u in (0, 1.6)])
    return build


def corner(b):
    around = np.radians(np.linspace(90, 180, 9))
    for radius, low, high, thick in ((25, 28, 31, 1.6), (24, 31, 32.6, 1.4), (7, 28, 31, 1)):
        for a, c in zip(around, around[1:]):
            b.hull([(16 + r * np.cos(t), -16 + r * np.sin(t), z)
                    for t in (a, c) for r in (radius - thick, radius + thick) for z in (low, high)])
    b.box(-9, 14, -16, -14, 30.6, 32.6)
    b.box(-8, 11, -11, -9, 30.6, 32.6)
    b.box(9, 11, -9, 8, 30.6, 32.6)
    b.box(14, 16, -14, 9, 30.6, 32.6)


def cable(b, x0, x1, side, z):
    b.box(x0, x1, side - .6, side + .6, z - .6, z + .6)


def beam(b, x):
    b.box(x - 1, x + 1, -8, 8, 26.5, 28.5)
    for side in (-SIDE, SIDE):
        b.box(x - 1.5, x + 1.5, side - 1, side + 1, 24.5, 30.5)


def station(b):
    cable(b, -16, 16, -SIDE, CABLE), cable(b, -16, 16, SIDE, CABLE), cable(b, -16, 16, -SIDE, CABLE + 2.5)
    beam(b, 14.5), beam(b, -14.5)
    b.hull([(x, y, z) for x in (-16, 16) for y, z in ((-6, 30), (0, 33.7), (6, 30), (-6, 29.4), (6, 29.4))])


def cap(b):
    """The end of the roof over the wheel, on the -x half."""
    cable(b, -16, -5, -SIDE, CABLE), cable(b, -16, -5, SIDE, CABLE)
    beam(b, -14.5)
    b.hull([(-16, y, z) for y, z in ((-6, 30), (0, 33.7), (6, 30), (-6, 29.4), (6, 29.4))]
           + [(0, 0, 33.7)] + [(4, y, z) for y in (-6, 6) for z in (29.4, 30)])


def wheel(b):
    round_ = [(9.4 * np.cos(t), 9.4 * np.sin(t)) for t in np.radians(np.arange(16) * 22.5)]
    b.box(-4.1, 4.1, -4.1, 4.1, 4.5, 28)
    b.hull([(x, y, z) for x, y in round_ for z in (28.6, 30.2)], cut=True)


def compiled():
    """Four pictures, the model, and how far above the track's base the game says they start."""
    yield (20508, 20509, 20510, 20511), arms(lambda t: RISE * t * t), 28
    yield (20512, 20513, 20514, 20515), arms(lambda t: RISE * (1 - (1 - t) ** 2) - 3.5), 28
    yield (20528, 20529, 20530, 20531), corner, 28
    yield (20502, 20503, 20504, 20505), station, 22
    yield (20544, 20545, 20546, 20547), cap, 4
    for frame in range(20540, 20544):
        yield (frame,) * 4, wheel, 4


def pylons():
    """Four pictures, where the pylon stands in the first, and how far above the base the game says it starts."""
    yield (20520, 20521, 20522, 20523), (0, 0), 1
    yield (20524, 20525, 20526, 20527), (0, 0), 1
    yield (20532, 20537, 20538, 20535), (0, -12), 0
    yield (20536, 20533, 20534, 20539), (12, 0), 0


def pylon(x, y):
    """Its two sides that face the viewer. The arms hide its upper part in the picture, so that shows the lower part."""
    half, step, out = 3.6, 12, []
    for z in range(0, 30, step):
        top, down = min(z + step, 30), None if z == 0 else (0, 0, -z)
        out += [face('c', [(x + half, y - half, z), (x + half, y + half, z), (x + half, y + half, top), (x + half, y - half, top)], down),
                face('c', [(x + half, y + half, z), (x - half, y + half, z), (x - half, y + half, top), (x + half, y + half, top)], down)]
    return out


def from_corner(source):
    """A single pixel counts from the tile's corner in the file, and from its middle here."""
    return ('pixel', source[1] + np.array([0, 16])) if source and source[0] == 'pixel' else source


def report(images, number, corners):
    missing, extra, *_ = misfit(corners, lambda *where: picture(images.sprite(number), *where))
    print(f'{number} missing {missing:.1%} too much {extra:.1%}')


def main():
    images = rct2.load_g1(f'{ROOT}/originals/g1.dat')
    blocks = {}

    def write(number, rotation, sequence, faces):
        blocks[f'g{number} {rotation} {sequence}'] = faces

    for numbers, build, above in compiled():
        for direction in range(4):
            shape, b = Shared(images), Turned(direction)
            build(b)
            shape.add([numbers[(direction + view) & 3] for view in range(4)], b.parts)
            for image, view, _, _, faces in shape.compile().faces.values():
                # Other rotations are placed from the height the game gives, along the line of sight.
                move = np.array([16, 16, 0]) - (above if view else 0)
                made = [(k, from_corner(s), quarter(p, view) + move) for k, s, p in faces]
                write(int(image[1:]), view, 0, made)
        b = Turned(0)
        build(b)
        for view, number in enumerate(numbers if numbers[0] != numbers[1] else numbers[:1]):
            report(images, number, [quarter(f, view) + [16, 16, 0] for part in b.parts.parts for _, f in part.facets])
    for numbers, (x, y), above in pylons():
        for direction, number in enumerate(numbers):
            px, py, _ = quarter(np.array([(x, y, 0)], float), direction)[0]
            faces = pylon(px + 16, py + 16)
            report(images, number, [c for _, c, _ in faces])
            write(number, 0, 0, [(k, None if s is None else ('shift', s), c) for k, c, s in faces])
            write(number, 2, 0, [(k, None if s is None else ('shift', s), c - above) for k, c, s in faces])
    column = slab(-1, 1, -3, 3, 1, 24)
    for number, faces in ((20506, column), (20507, mirror(column))):
        report(images, number, [c for _, c, _ in faces])
        write(number, 0, 2, [(k, None if s is None else ('shift', s), c) for k, c, s in faces])

    lines = []
    for name, faces in blocks.items():
        lines.append('faces')
        for kind, source, corners in faces:
            words = [kind + ('-' if source is None else source[0][0])] + ([] if source is None else ['%g' % round(v, 2) for v in source[1]])
            lines.append(' '.join(words + ['%.4g' % v for v in corners.ravel()]))
        lines.append(f'picture {name}')
    with open(f'{ROOT}/shapes/track/lift.txt', 'w') as f:
        f.write('\n'.join(lines) + '\n')
    print(len(blocks), 'pictures', sum(map(len, blocks.values())), 'faces')


if __name__ == '__main__':
    main()
