from carkit import Car
from shapekit import Shape

shape = Shape('rct1.ride.sports_cars')
car = Car(shape)
body = car.body
body.hull([(x, y, z) for y in (-5.3, 5.3) for x, z in ((-12, .8), (-12, 4.2), (-11, 5.2), (-1.8, 5.2), (-1.8, .8))])
body.hull([(x, y, z) for y in (-5.3, 5.3) for x, z in ((12, .8), (12, 4.2), (11, 5.2), (3.6, 5.2), (3.6, .8))])
body.box(-1.8, 3.6, -4.7, 4.7, .8, 2)
car.walls(-1.8, 3.6, 5.3, .8, 5.2)
body.box(3.5, 5, -5, 5, 5.2, 7.2)
for x in (-12.8, 12):
    body.box(x, x + .8, -5.5, 5.5, .8, 3.6)
car.wheels((-7.1, 7.1), 4, 5.6, 2, 2.2)
car.riders(1.8, (-2.8, 2.8), 2.5, 8.2, 13.8)
