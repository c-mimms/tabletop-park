"""Pizza hut: a small house with a sloping tiled roof, a side bay, a red awning and a metal chimney."""
from shapekit import Parts, Shape

stall = Parts()
X0, X1, Y0, Y1 = -15.5, 11.2, -16, 14.5
BACK, SILL, HEAD = X0 + 3.5, 13.5, 23


def roof(x):
    return 30.8 - (x + 15.5) * .26


def under_roof(x0, x1, y0, y1, z0=0):
    stall.hull([(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, roof(x) - 1.9)])


under_roof(BACK, X1, Y0, Y1)
under_roof(X1 - .1, 14, Y0 + .05, -1.5)
stall.box(X0, BACK + .1, Y0, Y1, 0, SILL)
under_roof(X0, BACK + .1, Y0, -13, SILL - .1)
under_roof(X0, BACK + .1, 12, Y1, SILL - .1)
under_roof(X0, BACK + .1, -13.1, 12.1, HEAD)
stall.hull([(x, y, roof(x) + z) for x in (-16.5, 15.5) for y in (-16.8, 15.5) for z in (-2, 0)])
stall.hull([(X0 + x, y, z) for x, a, b in ((-2.2, 21.5, 23.5), (.1, 24.5, 29)) for y in (Y0, Y1) for z in (a, b)])
stall.ring(-4, 7, 1.6, 1.6, roof(-4) - .5, 39.5, 8, cut=True).ring(-4, 7, 2.2, 2.2, 39.4, 42, 8, cut=True)

shape = Shape('rct2.ride.pizzs')
shape.views(['o3', 'o4', 'o5', 'o6'], stall)
