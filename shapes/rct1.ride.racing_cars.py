from carkit import Car
from shapekit import Shape

shape = Shape('rct1.ride.racing_cars')
car = Car(shape)
body = car.body
body.hull([(-5, -3.2, 1.6), (-5, 3.2, 1.6), (-5, -3.2, 3.4), (-5, 3.2, 3.4), (-5, -1.6, 5.2), (-5, 1.6, 5.2),
           (-10, -2.6, 1.8), (-10, 2.6, 1.8), (-10, -2.2, 3), (-10, 2.2, 3), (-9, -1.3, 4), (-9, 1.3, 4)])
body.hull([(x, y, z) for x, w, h in ((-5, 3.2, 4.6), (-1.4, 3.7, 5.4)) for y in (-w, w) for z in (1.4, h)])
body.box(-1.4, 3.4, -3.1, 3.1, 1.4, 2.4)
car.walls(-1.4, 3.4, 3.7, 1.4, 5)
body.hull([(x, y, z) for x, w, h in ((3.4, 3.7, 5.6), (9.3, 2.6, 4)) for y in (-w, w) for z in (1.4, h)])
body.box(7.9, 10.6, -4, 4, 5.8, 7.4)
body.box(8.2, 9.2, -1, 1, 4, 5.8)
car.wheels((-5.3, 5.6), 3.9, 6, 2.6, 2.4)
car.riders(1.6, (0,), 3, 9, 14)
