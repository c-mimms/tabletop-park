"""Chip shop: a hut with a sloping green roof, a side annex and a giant walking figure on top."""
from shapekit import Parts, Shape

stall = Parts()
X0, X1, Y0, Y1 = -15, 9.5, -15, 14


def roof(x):
    return 34.8 - (x + 16) * .27


stall.hull([(x, y, z) for x in (X0, X1) for y in (Y0, Y1) for z in (0, roof(x) - 2)])
stall.hull([(x, y, roof(x) + z) for x in (-16.2, 10.8) for y in (-15.7, 15) for z in (-2.1, 0)])
stall.box(X1 - .1, 15, Y0 + .05, -1, 0, 24.5)
stall.hull([(x, y, roof(x) + z) for x in (-14.5, -4.5) for y in (-9, 8) for z in (-.1, 4)])
stall.bar((11.5, -2.5, 24), (11.5, -2.5, 33), 1.8, cut=True).ring(11.5, -2.5, 2.2, 1.8, 32.5, 36, 6, cut=True)

hips, chest = (-11, -.5, 49), (-11, .5, 60)
for foot, knee in (((-11.5, 4.5, 36), (-11.5, 2.5, 43)), ((-10, -6, 36), (-10.5, -3.5, 43))):
    stall.bar(foot, knee, 2, cut=True).bar(knee, hips, 2.2, cut=True)
stall.lathe(-11, 0, [(2.5, 47), (4, 52), (4.5, 59), (2.5, 63)], 8, cut=True)
stall.lathe(-11, 1.5, [(2.5, 61), (4.3, 65), (4, 69), (2, 71)], 8, cut=True)
stall.bar(chest, (-11.5, -5, 63), 2, cut=True).bar((-11.5, -5, 63), (-12.3, -3, 74), 2, cut=True)
stall.ring(-12.5, -2.5, 2.8, 2.2, 73, 80, 6, cut=True)
stall.bar(chest, (-11.5, 6.5, 56), 2, cut=True).bar((-11.5, 6.5, 56), (-12, 9.5, 49), 2, cut=True)
stall.ring(-12, 10, 2, 2.4, 43.5, 49.5, 6, cut=True)

shape = Shape('rct2.ride.chpsh')
shape.views(['o3', 'o4', 'o5', 'o6'], stall)
