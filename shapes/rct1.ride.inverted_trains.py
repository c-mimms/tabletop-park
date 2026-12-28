from carkit import Car
from shapekit import Shape

car = Car(Shape('rct1.ride.inverted_trains'))
shape, body = car.shape, car.body
for y in (-7.2, 7.2):
    body.lathe(2.2, y, [(.7, -4.2), (3.6, -.3), (1.3, .9), (.8, 2.4)], 8)
body.box(0., 4.8, -1.2, 1.2, -4.5, 0.)
body.box(0., 4., -7.8, 7.8, -4.5, -2.3)
body.box(0., 2.1, -3.7, 4.5, -9.7, -5.9)
body.box(-1.6, 2.5, -5.5, 5.5, -18.1, -10.6)
body.box(-4.3, 2., -5.2, 5.2, -22.1, -17.7)
for y in (-3., 3.):
    for d in (-2.2, 2.2):
        body.box(-3.6, -.9, y + d - .3, y + d + .3, -17.6, -10.9)
body.box(-5.2, -2.4, -6.5, 6.5, -19., -18.5)
car.riders(-1.9, (-3.3, 3.3), -17.1, -13.2, -7.5, legs=(-18.9, -16.2))
