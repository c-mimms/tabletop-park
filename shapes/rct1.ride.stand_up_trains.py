from carkit import Car
from shapekit import Shape

car = Car(Shape('rct1.ride.stand_up_trains'))
shape, body = car.shape, car.body
body.box(-11.3, 12, -6.7, 6.7, -.3, 1)
car.walls(-7, 12, 6.7, 1, 3.6)
body.box(11.2, 12, -6.1, 6.1, 1, 3.6)
body.hull([(x, y, z) for y in (-6.7, 6.7) for x, z in ((-7, 1), (-7, 5.6), (-9, 5.4), (-11.3, 3.4), (-11.3, 1))])
for back in (0, 8.3):
    body.box(back + 1.4, back + 2.4, -1.9, 1.9, 1, 11)
    body.box(back + 1.4, back + 2.4, -.8, .8, 11, 13.6)
    for y in (-3, 3):
        body.box(back + 1.4, back + 2.6, y - .9, y + .9, 1, 9.4)
        body.box(back + 1.2, back + 3, y - 1.7, y + 1.7, 9.4, 15)
        for at in (y - 2.1, y + 2.1):
            body.panel([(back + x, at, z) for x, z in ((-5, 7.5), (1.4, 7.5), (1.4, 14.6), (-1, 16), (-3.4, 15.4), (-5, 13))])
    people = car.riders(back - 1.7, (-3, 3), 7, 12.8, 17.8, broad=2)
    for y in (-3, 3):
        people.box(back - 2.8, back - .6, y - 1.5, y + 1.5, 1, 7)
