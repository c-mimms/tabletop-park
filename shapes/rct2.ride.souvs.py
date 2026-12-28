"""Souvenir stall: a wooden shed with a sloping roof, an open counter full of trinkets and red and white parasols."""
from shapekit import Parts, Shape

W, FRONT, IN, COUNTER = 13.2, -12.8, -5, 10


def roof(x):
    return 24.2 - x * .515


def wall(parts, x0, x1, y0, y1, z0, cut=False):
    parts.hull([(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, roof(x) - 1.4)], cut)


stall = Parts()
wall(stall, IN, W, -W, W, 0)
stall.box(FRONT, -10, -W, W, 0, COUNTER)
for y0 in (-W, W - 1.2):
    wall(stall, FRONT, IN, y0, y0 + 1.2, 0)
stall.hull([(x, y, roof(x) + z) for x in (-16, 16) for y in (-16, 16) for z in (-1.5, .5)])

for y in (-10, 10):
    stall.lathe(-10, y, [(7.3, 33.5), (5, 36.5), (.5, 38.5)], 8, cut=True)
    stall.bar((-10, y, 29), (-10, y, 34), 1.2, cut=True)
for y in (-14.2, 14.2):
    stall.hull([(3 + 7.2 * a, y + d, 11 + 7.2 * b) for d in (-.6, .6) for a, b in
                ((1, .4), (.4, 1), (-.4, 1), (-1, .4), (-1, -.4), (-.4, -1), (.4, -1), (1, -.4))], cut=True)

shape = Shape('rct2.ride.souvs')
shape.views(['o3', 'o4', 'o5', 'o6'], stall)
