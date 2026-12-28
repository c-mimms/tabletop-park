"""Jungle station huts: open posts, low side walls, a dark floor and a ridged roof. The entrance has a sign box
with an open top and four posts. All four posts are one height, so the back one reads as a centre pole."""
import numpy as np
from covers import covers
from shapekit import Part, Parts, Shape

W, THICK, LOW = 15.8, .8, 15.5
EAVE, RIDGE, ROOF = 28.0, 36.5, 16.3
JAMB = 6.5
POST = .9
NAME = 'rct2.station.jungle'


def post(parts, x, y, z0, z1, h=POST):
    return parts.box(x - h, x + h, y - h, y + h, z0, z1, cut=True)


def hut():
    parts = Parts()
    edge = W - POST
    for side in (1, -1):
        outer, inner = side * W, side * (W - THICK)
        parts.box(-W + THICK, W - THICK, min(outer, inner), max(outer, inner), 0, LOW, cut=True)
        for a, b in ((-W, -JAMB), (JAMB, W)):
            parts.box(min(outer, inner), max(outer, inner), a, b, 0, LOW, cut=True)
        for along in (-edge, 0, edge):
            post(parts, along, side * edge, 0, 27.5)
        for along in (-JAMB - POST, JAMB + POST):
            post(parts, side * edge, along, 0, 27.5)
    return parts.gable(-ROOF, ROOF, -ROOF, ROOF, EAVE, RIDGE, cut=True)


def sign_box(parts, r=10.0, low=38.0, high=50.5, t=.5):
    parts.box(-8.5, 8.5, -8.5, 8.5, 30, low, cut=True)
    for side in (-r, r):
        parts.box(side - t, side + t, -r - t, r + t, low, high, cut=True)
        parts.box(-r + t, r - t, side - t, side + t, low, high, cut=True)
    for x in (-7.2, 7.2):
        for y in (-7.2, 7.2):
            post(parts, x, y, 44, 61)
    return parts


def inner_face(back, xs, ys, top, normal):
    part = Part([(a, b, c) for a in xs for b in ys for c in (0, top)], 'c')
    part.facets = [f for f in part.facets if f[0] @ normal > .9]
    back.parts.append(part)


def inside():
    """What a back picture shows: the end of each door wall behind the doorway, and the side walls seen through it."""
    back, near = Parts(), W - THICK
    for way in (1, -1):
        inner_face(back, (way * (W - .3), way * (W - .05)), (-way * W, -way * JAMB), 26, (way, 0, 0))
        inner_face(back, (-near, near), (way * (near - .1), way * (near - .05)), LOW, (0, -way, 0))
    return back


class OpenHut(Shape):
    """A Shape with flat dark floors. The game's pictures show the floor only in patches between the walls, so a
    floor laid under them would have holes. Every floor point shows one dark pixel of a back picture instead."""

    def compile(self):
        super().compile()
        places = self.places()
        floors = (('o1', .05, W - .4), ('o9', .05, W - .4), ('o5', 41.0, 9.6))
        for image, height, r in floors:
            key = f'{image}/0'
            x, y = places[key][self.faces[key][2]]
            sx, sy, pixels = self.sprites[image]
            row, column = darkest(self, self.sprites[image.replace('o5', 'o1')][2], pixels)
            corners = np.array([(-r, -r, height), (r, -r, height), (r, r, height), (-r, r, height)])
            self.faces[key][4].append(('s', ('pixel', np.array((x + sx + column + .5, y + sy + row + .5))), corners))
        return self


def darkest(shape, floor, pixels):
    """(row, column) in pixels of the floor's colour: the commonest dark one in the back picture."""
    colours = next(iter(shape.colours.values()))
    dark = [v for v in set(floor[floor > 0].tolist()) if shape.palette[colours[v]].sum(dtype=int) < 120]
    value = max(dark, key=lambda v: (floor == v).sum())
    row, column = next(zip(*(pixels == value).nonzero()))
    return int(row), int(column)


shape = OpenHut(NAME)
entrance, way_out = sign_box(hut()), hut()
back = inside()
for first, outside in ((1, entrance), (9, way_out)):
    shape.views([f'o{first + v}' for v in range(4)], back)
    shape.views([f'o{first + 4 + v}' for v in range(4)], outside)
shape.views(['sign'] * 4, Parts().box(-10.6, 10.6, -10.6, 10.6, 40, 50.5), overlay=True)
covers(shape, (16, 29.5), (0, 37.5), rise=8.5)
