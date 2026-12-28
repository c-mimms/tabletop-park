"""Ice stall: a giant striped tub of scoops with a wafer, a candy straw and a lolly, and a serving booth with an awning."""
import numpy as np

from shapekit import Parts, Shape

TUB = 3.5, -.5


def ball(parts, x, y, z, r):
    parts.lathe(x, y, [(r * .55, z - r), (r * .93, z - r * .5), (r, z), (r * .87, z + r * .55), (r * .5, z + r * .9)], 10)


stall = Parts()
stall.ring(*TUB, 11, 11.6, 0, 3, 16).ring(*TUB, 11.6, 13.7, 3, 26, 16)
x, y = TUB
for dx, dy in ((6.5, 0), (0, -6.5), (0, 6.5), (-6, 0)):
    ball(stall, x + dx, y + dy, 26.5, 6.8)
ball(stall, x - 1.5, y, 32.5, 8.2)
stall.bar((11.5, 0, 33), (14.3, 1.3, 54.5), 3.6)
stall.hull([(x + 3.1 * np.cos(a), y + 3.1 * np.sin(a), z) for x, y, z in ((-9, -9, 21), (-12.3, -12.3, 48))
            for a in np.arange(8) * np.pi / 4])
stall.lathe(-11.5, 10, [(3, 22), (5, 25), (5, 39), (2.5, 43.5)], 10)

stall.box(-11, 0, -10.5, 10.5, 0, 18)
stall.box(-13.6, -10.9, -10.5, 10.5, 0, 6.5)
for y0, y1 in ((-10.5, -7.5), (7.5, 10.5)):
    stall.box(-13.6, -10.9, y0, y1, 6.4, 18)
stall.hull([(x, y, z) for y in (-13.5, 13.5) for x, z in ((-17, 16.5), (-17, 20.5), (-8, 16.5), (-8, 24.5))], cut=True)

shape = Shape('rct1.ride.fruity_ices_stall')
shape.views(['o3', 'o4', 'o5', 'o6'], stall)
