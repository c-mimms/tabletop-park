from carkit import Car
from shapekit import Shape

car = Car(Shape('rct1.ride.bumper_boats'))
shape, body = car.shape, car.body
body.lathe(0, 0, [(5.3, -3.), (9., .2), (5.3, 2.3)], 14)
body.tube(0, 0, 7.3, 1.4, 2., 3.8, 14)
body.hull([(x, y * s, z) for s in (-1, 1) for x, y in ((5.7, .8), (6.5, 5.)) for z in (3.7, 5.8)])
body.box(-3.9, -2.5, -.4, .4, 1.5, 4.5)
car.riders(2., (-2.4, 2.4), 4.1, 8.9, 12.8, legs=(1.6, 4.8))
