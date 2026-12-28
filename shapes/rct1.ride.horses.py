from carkit import Car
from shapekit import Shape

car = Car(Shape('rct1.ride.horses'))
shape, body = car.shape, car.body


def side(outline, half):
    body.hull([(x, y, z) for y in (-half, half) for x, z in outline])


body.box(-7.4, 7.5, -1.5, 1.5, -1.7, 2.7)
for y in (-1.9, 1.9):
    body.box(-.6, .3, y - .3, y + .3, -7, 0)
for x in (-2, 2):
    body.box(x - .5, x + .5, -.8, .8, 2.7, 7.8)
body.hull([(x, y, z) for x in (-4, 6) for y, z in ((-1.6, 7.6), (1.6, 7.6), (-2.4, 9), (2.4, 9), (-2.4, 11.6), (2.4, 11.6), (-1.4, 12.6), (1.4, 12.6))])
side(((-3, 8), (-3, 13), (-6, 15.3), (-11.5, 15.3), (-11.5, 11), (-7, 8.6)), 1.3)
side(((6, 12.4), (6, 13.6), (11, 14.2), (11, 13)), .5)
for y in (-1.7, 1.7):
    for near, far in (((-4, 10), (-11.8, 4.2)), ((5, 10.4), (12, 5.6))):
        body.hull([(x, y + side, z + up) for x, z in (near, far) for side in (-.6, .6) for up in (-1.1, 1.1)])
for x in (-3.4, 5.6):
    for y in (-2.7, 2.7):
        body.box(x - .35, x + .35, y - .3, y + .3, 6, 16)
    body.box(x - .35, x + .35, -2.7, 2.7, 15.3, 16)
people = car.riders((-.8, 3.6), (0, 0), 12.6, 18.4, 24.3, broad=2.8)
for x in (-.8, 3.6):
    for y in (-2.9, 2.9):
        people.box(x - 1.6, x + .6, y - .6, y + .6, 6.8, 13)
