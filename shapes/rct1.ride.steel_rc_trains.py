from carkit import Car
from shapekit import Shape

shape = Shape('rct1.ride.steel_rc_trains')


def seat(body, x, half):
    body.box(x, x + 1.2, -half, half, .5, 13.4)
    body.box(x - 3.6, x, -half, half, .5, 5.5)


lead = Car(shape, 0)
body = lead.body
body.box(-3.5, 14.8, -6, 6, -.7, .5)
for x0, x1 in ((9.9, 14.8), (0, 6.4)):
    lead.walls(x0, x1, 6, .5, 8.8)
body.box(14, 14.8, -5.4, 5.4, .5, 8.8)
body.hull([(x, y, z) for y in (-6, 6) for x, z in ((-3.5, -.7), (-3.5, 9), (-7, 8.8), (-14.1, 3.8), (-14.1, 1.2), (-11, -.7))])
for x in (12.2, 3):
    seat(body, x, 5)
for x in (1.4, 10.8):
    lead.riders(x, (-2.8, 2.8), 5.5, 10.4, 15.7, legs=(1, 6.5))

car = Car(shape, 1)
body = car.body
body.box(-8.5, 9.8, -6.1, 6.1, -.4, .7)
for x0, x1 in ((5.7, 9.8), (-4.2, 1.4)):
    car.walls(x0, x1, 6.1, .7, 8.8)
body.box(9.8, 10.6, -6.1, 6.1, -.4, 8.8)
body.box(-9.3, -8.5, -6.1, 6.1, -.4, 8.8)
for x in (8, -1.4):
    seat(body, x, 5)
for x in (-3.4, 6.2):
    car.riders(x, (-2.8, 2.8), 5.5, 10.9, 16.3, legs=(1, 6.5))
