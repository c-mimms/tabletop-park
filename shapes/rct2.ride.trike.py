from carkit import Car
from shapekit import Shape

car = Car(Shape('rct2.ride.trike'))
shape, body = car.shape, car.body
car.wheels((7.1,), 6.5, 7.5, 4.7, 6.5, sides=12)
car.wheels((-9.2,), .2, 1.1, 2.6, 4.1, sides=12)
body.box(0., 6.2, -7.3, 7.3, 5.4, 8.)
body.box(5.4, 6.5, -5.8, 5.8, 7.2, 12.2)
for y in (-2.4, 2.4):
    body.bar((-9.4, y, .1), (-7.6, y, 7.6), 1.7, cut=True)
    body.bar((-7., y, 7.), (-2.3, y, 14.), .6, cut=True)
    body.bar((-3.4, y, 14.1), (-.3, y, 11.4), 1.7, cut=True)
body.box(-1.9, -1., -4.4, 4.4, 11.4, 14.1, cut=True)
body.box(-6.2, -.2, -1.4, 1.4, 6., 13.9, cut=True)
body.box(-1.9, 3.3, -1.9, 1.9, 3.6, 8.5)
car.riders(3.1, (-3.1, 3.1), 10.2, 15.8, 21.4, legs=(6., 12.2))
