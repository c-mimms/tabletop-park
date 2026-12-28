from carkit import Car
from shapekit import Shape

car = Car(Shape('rct1.ride.bobsleigh_trains'))
shape, body = car.shape, car.body
body.box(-9.7, 8.4, -4.2, 4.2, -.8, 2.4)
car.loft([(-9.6, 5.1, 1.8, 3.3), (-6.9, 5.1, 3., 4.4), (-3.8, 5.3, 1.6, 5.6)])
car.walls(-5.6, 7.9, 5., 0., 5.1)
body.box(-3.1, 9.1, -4.9, 4.9, 0., 2.4)
car.loft([(6.5, 4.9, 3.5, 6.4), (8.7, 4.2, 2.1, 9.4), (10.1, .6, 3., 6.7)])
car.riders((5.7, 1.8), (0, 0), 2.4, 6.9, 12.2)
