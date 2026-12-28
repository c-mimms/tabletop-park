from carkit import Car
from shapekit import Shape

shape = Shape('rct1.ride.pickup_trucks')
car = Car(shape)
body = car.body
body.box(.7, 10.6, -5.1, 5.1, 2.4, 4)
car.walls(.7, 10.6, 5.1, 4, 7.5)
body.box(10, 10.6, -4.5, 4.5, 4, 7.5)
body.hull([(x, y, z) for x, w, z in ((.7, 5.1, 2.4), (0, 5.1, 2.4), (.7, 5.1, 10), (0, 5.1, 10), (.7, 4.2, 15.5), (0, 4.2, 15.5)) for y in (-w, w)])
body.box(-5.4, 0, -4.5, 4.5, 2.4, 3.6)
car.walls(-5.4, 0, 5.1, 2.4, 8)
body.taper((-4.8, 0, -4.4, 4.4), 14.2, (-4, 0, -3.8, 3.8), 15.5)
for y in (-4.3, 4.3):
    body.bar((-4.6, y, 14.4), (-5.8, y * 1.09, 7.8), .7)
body.hull([(-5.4, y, z) for y in (-5.1, 5.1) for z in (2.4, 7)] + [(-5.4, y, 8) for y in (-4.2, 4.2)]
          + [(-9.6, y, z) for y in (-4.6, 4.6) for z in (2.4, 5.5)] + [(-8.6, y, 7.2) for y in (-3.6, 3.6)]
          + [(-10.2, y, z) for y in (-3.6, 3.6) for z in (2.4, 5)])
car.wheels((-4.6, 5.7), 3.4, 5, 1.9, 2.2)
car.riders(-2.4, (0,), 4, 9, 13.8, broad=3.2)
