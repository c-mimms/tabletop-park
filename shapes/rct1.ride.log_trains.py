from carkit import Car
from shapekit import Shape

car = Car(Shape('rct1.ride.log_trains'))
shape, body = car.shape, car.body
body.box(-6.8, 6.7, -6.2, 6.2, .4, 5.4)
body.box(-6.8, -2.8, -6.2, 6.2, 5.4, 7.9)
body.box(1.4, 6.7, -6.2, 6.2, 5.4, 7.9)
body.box(5.4, 6.7, -5, 5, 7.9, 8.8)
body.box(-3.2, -2.6, -5.6, 5.6, 7.9, 9.4)
car.riders(3.2, (-3.1, 3.1), 7.9, 11.3, 16.8, legs=(5.4, 8.4))
