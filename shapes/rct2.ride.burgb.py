"""Burger stall: a giant bun held open, with a counter, sauce bottles and an oval sign in its mouth."""
import numpy as np
from shapekit import Parts, Shape, tilt

SIDES, R, DISH = 16, 16.4, 11

stall = Parts()
stall.lathe(0, 0, [(10, 0), (14.5, 3), (R, 7), (R, DISH)], SIDES)

lid = Parts()
lid.ring(0, 0, R + .5, R + .5, DISH, DISH + 2.2, SIDES)
lid.lathe(0, 0, [(R - .4, DISH + 2.1), (14.6, DISH + 5), (12, DISH + 8), (7.5, DISH + 10), (0, DISH + 11)], SIDES)
stall.parts += lid.moved(tilt(-28, (R, 0, DISH))).parts

circle = [(13 * np.cos(a), 13 * np.sin(a)) for a in np.linspace(0, 2 * np.pi, 17)]
inside = [(max(x, 2), y) for x, y in circle]
stall.hull([(x, y, z) for x, y in inside for z in (DISH - .5, DISH + .6 + .65 * (R - x))])

stall.box(-16, -9, -9, 12, 8.5, 11.6)
for y, top in ((-7, 17), (-4, 16)):
    stall.ring(-13.5, y, 1.2, .8, 11.5, top, 6)
sign = Parts().hull([(x, y, z) for x in (-10.5, -9) for y, z in ((-9.5, 22), (-6, 19), (6.5, 19), (10.5, 22), (10.5, 25), (6.5, 28.5), (-6, 28.5), (-9.5, 25))])
stall.parts += sign.moved(tilt(-5, (-9.75, .5, 24), 'z')).parts

shape = Shape('rct2.ride.burgb')
shape.views(['o3', 'o4', 'o5', 'o6'], stall)
