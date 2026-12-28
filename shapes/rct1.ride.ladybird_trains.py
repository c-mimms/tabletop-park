from carkit import Car
from shapekit import Shape

shape = Shape('rct1.ride.ladybird_trains')
car = Car(shape)
body = car.body
body.box(-5.6, 5.2, -6, 6, 0, 1.6)
for s in (-1, 1):
    body.hull([(x, y * s, z) for y in (5, 5.9) for x, z in ((-.4, 1.6), (4.2, 1.6), (4.2, 9.2), (.8, 9.2), (-.4, 7))])
    body.hull([(x, y * s, z) for x, y in ((4.2, 5), (4.2, 5.9), (5.6, 4.2), (4.8, 3.8)) for z in (1.6, 9.4)])
body.box(4, 5.6, -4.2, 4.2, 1.6, 10)
body.box(-.2, 4, -5, 5, 1.6, 5)
body.hull([(x, y, z) for x in (-5.6, -4.4) for y, z in ((-5.4, 1.6), (5.4, 1.6), (-5.9, 5), (5.9, 5), (-5, 8.6), (5, 8.6), (-3, 9.6), (3, 9.6))])
car.riders(1.8, (-2.9, 2.9), 5, 11.3, 16.6, legs=(2, 7))
