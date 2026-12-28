from carkit import Car
from shapekit import Shape

car = Car(Shape('rct1.ride.motorbikes'))
shape, body = car.shape, car.body
body.box(-7.2, 7.6, -3.1, 3.1, -1., 2.6)
body.box(0., 1.3, -1.4, 1.4, -6.8, -2.6)
for x, z, size in ((-9.1, 7.3, 3.4), (5.4, 7.5, 2.7)):
    body.hull([(x + size * a, y, z + size * 1. * b) for y in (-.7, .7) for a, b in ((1, .5), (1, -.5), (.5, 1), (.5, -1), (-1, .5), (-1, -.5), (-.5, 1), (-.5, -1))])
body.box(-4.5, 6.6, -1.9, 1.9, 6.6, 10.8)
car.loft([(-8.5, .7, 12., 15.1), (-3.1, 1.9, 8.9, 14.9), (.9, .5, 11.3, 14.6), (8.5, 3.2, 12., 14.6)])
body.box(7.8, 8.7, -.9, .9, 11.2, 14.3)
body.hull([(x, y, z) for x, z in ((-6.8, 15.2), (-5.2, 11.6)) for y in (-3., 3.) for z in (z, z + .6)], cut=True)
car.riders((2.4, .7), (0, 0), 7.8, 21.1, 24.8, legs=(8., 22.8), broad=2.6)
