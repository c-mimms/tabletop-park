from carkit import Car
from shapekit import Shape

car = Car(Shape('rct1.ride.reverse_freefall_car'))
shape, body = car.shape, car.body
body.box(-9.6, 10.2, -11.2, 11.2, 4.4, 5.8)
car.walls(-10.8, 10.5, 10.2, 7.4, 9., .7)
body.hull([(x, y, z) for y in (-9.7, 9.7) for x, z in ((-10.5, 4.1), (-21.5, 7.6), (-12.1, 17.4), (-11.5, 17.1))])
body.box(-11.7, -9.8, -8.1, 8.1, 7.8, 15.4)
body.box(12.1, 13., -8.5, 8.5, 10., 19.5)
car.walls(9.3, 15.2, 9.6, 5.9, 17.5, 3.8)
body.box(14.6, 18.4, -6.9, 6.9, 7.3, 11.4)
for x in (-2.8, 3.5, 9.1):
    body.box(x - 1.1, x + .8, -6.3, 6.3, 9.6, 16.9)
    body.box(x - 2.1, x - .3, -8.9, 8.9, 6.9, 9.8)
car.wheels((-13.5,), 7.2, 10.1, 6.6, 3.6)
car.wheels((16.3,), 6.2, 9.9, 6.9, 4.1)
body.hull([(x, y + 5.3 * c, 11.6 + 2.3 * s) for y in (0,) for x in (16.2, 17.) for c, s in ((1, 1.3), (1.3, 1), (-1.3, 1), (-1, 1.3), (-1, -1.3), (-1.3, -1), (1.3, -1), (1, -1.3))])
car.riders(-4.3, (2.9, -3.1), 9.1, 13.7, 19.4, legs=(6.9, 10.9))
car.riders(1.4, (-.1, -6.3), 8.5, 12.9, 19.1, legs=(7.6, 9.7))
car.riders(7.7, (-0., -5.7), 8.5, 15.6, 19.1, legs=(7.9, 9.9))
car.riders((8., 2.1), (6., 6.3), 11., 14.5, 19.4, legs=(8.2, 10.9))
