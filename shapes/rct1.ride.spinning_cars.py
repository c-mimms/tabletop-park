from carkit import Car
from shapekit import Parts, Shape

car = Car(Shape('rct1.ride.spinning_cars'))
shape, body = car.shape, car.body
shape.swing = 0, 0, 'spins'


def outward(parts, side, points):
    x, y = ((1, 0), (0, 1), (-1, 0), (0, -1))[side]
    parts.hull([(out * x - across * y, out * y + across * x, z) for out, across, z in points])


def block(parts, side, r0, r1, half, z0, z1, middle=0):
    outward(parts, side, [(r, middle + a, z) for r in (r0, r1) for a in (-half, half) for z in (z0, z1)])


body.lathe(0, 0, [(5.2, -1.6), (7.5, -.8), (7.5, 1)], 12)
body.ring(0, 0, 3, 3, 1, 5, 8)
body.lathe(0, 0, [(1.1, 15), (1.2, 17), (2, 20.4), (2.9, 21.2), (2.9, 23), (2, 23.8)], 8)
for side in range(4):
    block(body, side, 1.5, 4, 2.9, 4, 14.5)
    outward(body, side, [(r, a, z) for r, a in ((4, -2.9), (4, 2.9), (0, 0)) for z in (14.5,)] + [(1, a, 17) for a in (-1, 1)])
    block(body, side, 4, 8.7, 2.9, 4.4, 5.4)
    for a in (-2.6, 2.6):
        block(body, side, 4, 8.7, .3, 5.4, 7.4, a)
        outward(body, side, [(r + d, a * .85 + b, z) for r, z in ((4, 14.6), (7, 7.5)) for d in (0, 1.1) for b in (-.5, .5)])
    block(body, side, 6.8, 7.8, 2.7, 6.8, 7.8)
for row in (1, 2):
    people = Parts(underside=True)
    for side in (row - 1, row + 1):
        x, y = ((5.6, 0), (0, 5.6), (-5.6, 0), (0, -5.6))[side]
        people.ring(x, y, 1.7, 2.2, 12, 14, 8)
        people.ring(x, y, 2.2, 1.2, 14, 16.8, 8)
        block(people, side, 4.2, 6.8, 2.6, 5.4, 12)
        block(people, side, 6.8, 10, 1.8, 5, 8)
    shape.views(car.row(row), people)
