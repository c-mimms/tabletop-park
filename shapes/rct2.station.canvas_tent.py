"""Canvas tent station huts: striped walls that spread at the base, a pyramid tent roof, thin poles and, on the
entrance, an open square sign frame."""
import numpy as np
from covers import covers
from shapekit import Part, Parts, Shape

SPREAD = [(0, 15.7), (10, 14.6), (34, 14.0)]
EAVE, APEX = 16.0, 52.0
POLE = 8.9
JAMB, DOOR, RECESS = 1.0, 31.0, 1.5


def half(z):
    return float(np.interp(z, *zip(*SPREAD)))


def walls():
    # The upper part starts just inside the lower one. Faces that only touch would show as a line in the doorway.
    (z0, w0), (z1, w1), (z2, w2) = SPREAD
    return Parts().tower([(w0, z0), (w1, z1)], cut=True).tower([(w1 + .05, z1 - .1), (w2, z2)], cut=True).tower([(14.8, 29.5), (EAVE, 36), (0, APEX)], cut=True)


def poles(parts, low, high):
    for x in (-POLE, POLE):
        for y in (-POLE, POLE):
            parts.bar((x, y, low), (x, y, high), 1.5, cut=True)
            parts.box(x - 1.3, x + 1.3, y - 1.3, y + 1.3, high, high + 1.6, cut=True)
    return parts


def frame(parts, r, low, high):
    """The sides have a little thickness so that they hide the roof, which would otherwise show their pixels."""
    t = .4
    for side in (-r, r):
        parts.box(side - t, side + t, -r - t, r + t, low, high, cut=True)
        parts.box(-r + t, r - t, side - t, side + t, low, high, cut=True)
    return parts


def inside():
    back = Parts()
    for way in (1, -1):
        def block(out0, out1, y0, y1, kind):
            for low, high in ((0, 10), (10, DOOR)):
                points = [(way * (half(z) - out), way * y(z), z) for z in (low, high) for out in (out0, out1) for y in (y0, y1)]
                part = Part(points, kind)
                part.facets = [f for f in part.facets if f[0][0] * way > .9]
                back.parts.append(part)
        block(.3, .05, lambda z: -half(z), lambda z: -JAMB, 'c')
        block(RECESS + .3, RECESS, lambda z: 2 - half(z), lambda z: half(z) - 2, 's')
    return back


shape = Shape('rct2.station.canvas_tent')
entrance = frame(poles(walls(), 40, 72.5), 10, 51.3, 59)
way_out = poles(walls(), 40, 46)
back = inside()
for first, outside in ((1, entrance), (9, way_out)):
    shape.views([f'o{first + v}' for v in range(4)], back)
    shape.views([f'o{first + 4 + v}' for v in range(4)], outside)
shape.views(['sign'] * 4, Parts().box(-10.4, 10.4, -10.4, 10.4, 50.5, 60), overlay=True)
covers(shape, (16, 28.5), (8, 31.5), (0, 38.5), side=16.5, thick=2, end=16.8, rise=15.5)
