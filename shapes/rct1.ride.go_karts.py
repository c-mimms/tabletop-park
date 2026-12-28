from carkit import Car
from shapekit import Shape

car = Car(Shape('rct1.ride.go_karts'))
shape, body = car.shape, car.body
body.box(-6.1, 6.1, -4., 4., .2, 1.3)
car.loft([(-5.6, 2.5, .9, 3.1), (-3.8, 2., .3, .5), (-2.5, 2., .3, 3.8)])
for y in (-1, 1):
    body.hull([(x, y * w, z) for w in (.3, 3.2) for x, z in ((-1.8, .8), (4.5, .8), (5.2, 5.5), (6.9, 5.8), (2., 4.5))])
body.box(4.7, 7.1, -2.2, 2.2, 0., 6.)
body.box(5., 6., -1.6, 1.6, 5., 7.3)
car.wheels((-4.8, 4.6), .1, 4., 0., 2.3)
car.riders(.7, (0,), 2.8, 9.4, 12.9, legs=(1.5, 5.8), broad=2.3)
