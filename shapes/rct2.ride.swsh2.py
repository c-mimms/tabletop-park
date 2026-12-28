"""Ship that turns right over: a boat and a counterweight on one arm, held from one side."""
import numpy as np

from shapekit import Parts, Shape, tilt

X, AXLE, STEP = -16, 75.3, -5

shape = Shape('rct2.ride.swsh2')


def disc(x, z, r, high, y0, y1, sides=10):
    a = np.arange(sides) * 2 * np.pi / sides
    return [(X + x + r * np.cos(t), y, z + high * np.sin(t)) for t in a for y in (y0, y1)]


def rib(x, half, top, waist, low, bottom):
    return [(X + x, y, z) for y, z in ((-half, top), (half, top), (-half, waist), (half, waist), (-low, bottom), (low, bottom))]


ship = Parts()
middle = [rib(0, 7.8, 32.8, 15.6, 2.4, 9.9), rib(18.5, 7.8, 33.4, 15.6, 2.4, 11.2), rib(33.2, 7., 36.8, 25., 5.2, 14.3), rib(41.6, 2.2, 39., 32.7, 0., 15.6)]
for e in (-1, 1):
    for a, b in zip(middle, middle[1:]):
        ship.hull([(X + (x - X) * e, y, z) for x, y, z in a + b])
ship.hull([(X + x, y, 30) for x in (-2.2, 2.2) for y in (-2.2, 2.2)] + [(X + x, y, 70) for x in (-4.3, 4.3) for y in (-1.8, 1.8)])
ship.hull([(X + x, y, 126) for x in (-2.3, 2.3) for y in (-2.3, 2.3)] + [(X + x, y, 80) for x in (-4.6, 4.6) for y in (-1.3, 1.3)])
ship.hull(disc(0, AXLE, 7.1, 9.2, -2.8, 2.8))
ship.hull(disc(0, AXLE, 3.7, 5., 4, 5.9, 8))
ship.hull(disc(0, 131.1, 6.1, 7.4, -2.8, 2.8))

shape.views(['o3', 'o19', 'o3', 'o19'], ship)
for r in range(1, 72):
    here, back = 35 + 2 * (r - 1), 35 + 2 * (71 - r)
    shape.views([f'o{here}', f'o{here + 1}', f'o{back}', f'o{back + 1}'], ship.moved(tilt(STEP * r, (X, 0, AXLE))))

frame = Parts()
frame.hull(disc(0, 75.1, 9., 10.7, -12.9, -2.7))
frame.hull([(X + x, y, 4.2) for x in (-7.8, 7.8) for y in (-16.8, -11.)] + [(X + x, y, 70) for x in (-4.4, 4.4) for y in (-11.6, -6.7)])
shape.views(['g21998', 'g21999', 'g22000', 'g22001'], frame)
