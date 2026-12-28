from carkit import Car
from shapekit import Shape

shape = Shape('rct1.ride.wooden_rc_trains')
shape.lean = 12, 20
car = Car(shape)
body = car.body
body.box(-9.5, 9.5, -7.3, 7.3, -.3, 1.4)
for front, back in ((3.6, 9.2), (-4.9, 1.2)):
    for y in (-6, 5.2):
        body.hull([(x, w, z) for w in (y, y + .8) for x, z in ((front, 1.3), (back, 1.3), (back, 12), (front + 1, 12), (front, 10.5))])
    body.box(back - 1.6, back, -5.3, 5.3, 1.3, 12)
    body.box(front + .5, back - 1.5, -5.3, 5.3, 1.3, 5)
body.box(-9.2, -8.2, -6, 6, 1.3, 12)
for y in (-6, 5.2):
    body.box(-8.3, -7.1, y, y + .8, 1.3, 12)
for x in (-3.6, 5.2):
    car.riders(x, (-3.2, 3.2), 5, 12.5, 17.5, broad=2.5)
