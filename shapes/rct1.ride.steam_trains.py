import numpy as np

from carkit import Car
from shapekit import TRUE, Shape

shape = Shape('rct1.ride.steam_trains')


def boiler(body, x0, x1, z, radius):
    angles = (np.arange(10) + .5) * 2 * np.pi / 10
    body.hull([(x, radius * np.cos(a), z + radius / TRUE[2] * np.sin(a)) for x in (x0, x1) for a in angles])


engine = Car(shape, 0)
body = engine.body
boiler(body, -14.5, 9.2, 10.2, 3.4)
body.box(-14.5, 9.2, -5.3, 5.3, 3, 9.2)
body.box(9.2, 14.8, -5.3, 5.3, 3.7, 18.2)
body.box(14.8, 16.2, -5.3, 5.3, 3, 4.3)
body.box(-20, -14.5, -5.3, 5.3, 2.8, 4.5)
body.box(-20.8, -20, -6, 6, 2.6, 4.5)
body.box(-14.1, -10.6, -6, 6, 1.2, 6)
body.ring(-12, 0, 1.4, 1.4, 12, 19.5, 8)
body.ring(-2.1, 0, 1.6, 1.4, 12, 17.8, 8)
body.ring(8.2, 0, 1.2, 1.2, 12, 17, 6)
engine.wheels((-7.5, -2, 3.5, 11), 3.5, 5.2, 2.4, 2)

tender = Car(shape, 1)
body = tender.body
body.box(-7, 7, -5.9, 5.9, 4.2, 5.4)
tender.walls(-7, 7, 5.9, 5.4, 12.7)
body.box(6.2, 7, -5.3, 5.3, 5.4, 12.7)
body.box(-7, -6.2, -5.3, 5.3, 5.4, 12.7)
body.box(-9.9, -7, -5.6, 5.6, 4.2, 9.8)
body.box(-6.2, 6.2, -5.3, 5.3, 5.4, 10.6)
body.box(-7, 5, -3.5, 3.5, 2, 4.2)
tender.wheels((-5.7, -1.4, 2.8), 3.5, 5.2, 3, 1.6)

coach = Car(shape, 2)
body = coach.body
body.box(-12, 13.4, -5.3, 5.3, 3.7, 5.2)
for x0, x1 in ((7.1, 13.4), (-1.4, 4.2), (-9.2, -3.5)):
    coach.walls(x0, x1, 5.3, 5.2, 11.7)
body.box(-14.1, -12, -5.3, 5.3, 3.7, 12.2)
for x in (12.2, 3.7, -4.8):
    body.box(x, x + 1.2, -4.7, 4.7, 5.2, 14)
    body.box(x - 3.5, x, -4.7, 4.7, 5.2, 7.5)
body.box(-11, 9, -3.5, 3.5, 2, 3.7)
coach.wheels((-10, -5.7, 4.2, 7.8), 3.5, 5, 2.6, 1.6)
for x in (-6.7, 1.8, 10.3):
    coach.riders(x, (-2.6, 2.6), 7.5, 13.6, 19.2, legs=(5.2, 9))
