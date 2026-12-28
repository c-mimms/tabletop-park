import numpy as np

from carkit import Car
from shapekit import Shape

shape = Shape('rct1.ride.logs')
for number, s in ((0, 1), (1, -1)):
    car = Car(shape, number)

    def block(x0, x1, outline):
        car.body.hull([(x * s, y, z) for x in (x0, x1) for y, z in outline])

    trough = ((-3.8, 0), (3.8, 0), (-5.6, 1.6), (5.6, 1.6))
    block(-13.4, 14.1, trough)
    block(11, 14.1, ((-5.6, 1.6), (5.6, 1.6), (-5.6, 4.2), (5.6, 4.2), (-4.4, 5), (4.4, 5)))
    block(-13.4, -9.6, ((-5.6, 1.6), (5.6, 1.6), (-5.6, 4.2), (5.6, 4.2), (-4.4, 5), (4.4, 5)))
    for y0, y1 in ((-5.6, -4), (4, 5.6)):
        block(-9.6, 11, ((y0, 1.6), (y1, 1.6), (y0, 4.4), (y1, 4.4)))
    for xs in ((-1.4, -5.3), (8.8, 4.6)):
        car.riders(np.array(xs) * s, (0, 0), 1.8, 8.4, 13.7)
