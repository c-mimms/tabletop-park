from carkit import Car
from shapekit import Shape

car = Car(Shape('rct1.ride.vertical_drop_trains'))
shape, body = car.shape, car.body
body.box(-5.6, 5.5, -13.8, 13.8, 3.1, 5.6)
body.box(2.9, 4.5, -13.4, 13.4, 2.5, 15.6)
body.box(-4.6, -3.6, -12.6, 12.6, 4.6, 6.6)
body.box(-2., 2.8, -13.5, 13.5, 3.6, 7.2)
body.box(-5.1, -4.2, -13.8, 13.8, 9.5, 10.4)
for y in (-13, -5, 5, 13):
    body.box(-5.8, -4.9, y - .4, y + .4, 4., 7.9)
for n in range(6):
    y = 47 * n / 10 - 47 / 4
    for d in (-6., 6.):
        body.box(-.4, 1.2, y + d - .2, y + d + .2, 10.1, 15.5)
    body.box(-1.4, 2.5, y - 1.7, y + 1.7, 7.4, 8.5)
    body.box(2.7, 4.1, y - 1.8, y + 1.8, 15.8, 17.6)
body.box(-9.7, 9.7, -2., 2., 2.7, 3.9)
for ys in ((11.8, 6.9), (2.3, -2.5), (-7.4, -11.9)):
    car.riders(1.1, ys, 7.7, 16.4, 18.4, legs=(2.9, 8.9), broad=1.7)
