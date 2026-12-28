"""Drinks stall: four giant cans, a cut-out sign and a bent straw.

The game draws it 2.6 units above the ground. The cans are carried down to the ground so that they do not float."""
from shapekit import Parts, Shape

APART, OUT = 8.1, 7.7

stall = Parts()
for x in (-APART, APART):
    for y in (-APART, APART):
        stall.lathe(x + .5, y, [(OUT - .6, 0), (OUT, 3.5), (OUT, 34), (OUT - .9, 37)], 12)
stall.hull([(x, y, z) for x in (-17.2, -16) for y, z in ((9.4, 2.6), (-7.1, 2.6), (-7.1, 33), (-4, 36.5), (0, 35), (9.4, 21))], cut=True)
stall.bar((-10, -8.4, 35), (-7.8, -10.7, 48.5), 1.6, cut=True).bar((-7.8, -10.7, 48.5), (-3.2, -2.7, 52.2), 1.6, cut=True)

shape = Shape('rct2.ride.drnks')
shape.views(['o3', 'o4', 'o5', 'o6'], stall)
