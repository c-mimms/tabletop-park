from carkit import Car
from shapekit import Shape

car = Car(Shape('rct1.ride.single_person_swinging_cars'))
shape, body = car.shape, car.body
shape.swing = 18, 0, 'hangs'
body.box(-1.2, 1.3, -1.4, 1.4, -4.6, .4)
for y in (-1, 1):
    body.bar((0, 1 * y, -4), (0, 2.9 * y, -5.4), 1)
    body.bar((0, 2.9 * y, -5.2), (0, 2.9 * y, -17.5), 1)
    body.bar((-2, 2 * y, -18.5), (-3.3, 2 * y, -23), 1)
body.bar((-3.3, -2.3, -23), (-3.3, 2.3, -23), 1)
body.lathe(0, 0, [(1.6, -21.6), (3.1, -20), (3.2, -17)], 8)
body.hull([(x, y, z) for x in (1.9, 3.1) for y, z in ((-3, -18), (3, -18), (-2.6, -15), (2.6, -15), (-1.2, -13.2), (1.2, -13.2))])
car.riders(1.1, (0,), -17, -11.6, -6, legs=(-20.4, -16.8), broad=2.6)
