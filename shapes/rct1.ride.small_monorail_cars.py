from carkit import Car
from shapekit import Shape

car = Car(Shape('rct1.ride.small_monorail_cars'))
shape, body = car.shape, car.body
body.box(-8.1, 8.1, -6, 6, .7, 2)
car.walls(-8.1, 8.1, 6, -2, 9.3)
for x in (-8.1, 7.5):
    body.box(x, x + .6, -5.4, 5.4, 2, 9.3)
for s in (-1, 1):
    body.box(*sorted((3.4 * s, 7.5 * s)), -5.4, 5.4, 2, 6.2)
    body.hull([(x * s, y, z) for y in (-6, 6) for x, z in ((8.2, 17.6), (8.2, 19), (0, 20.2), (0, 21.8))])
    for y in (-5.7, 5.7):
        body.box(*sorted((7.4 * s, 8 * s)), y - .3, y + .3, 9.3, 17.9)
for s in (-1, 1):
    people = car.riders(5 * s, (-3.3, 3.3), 6.3, 11, 16)
    for y in (-3.3, 3.3):
        people.box(*sorted((s, 3.5 * s)), y - 1.6, y + 1.6, 4, 7.8)
