from carkit import Car
from shapekit import Parts, Shape

car = Car(Shape('rct1.ride.river_rapids_boats'))
shape, body = car.shape, car.body
shape.swing = 0, 0, 'spins'


def outward(parts, side, r0, r1, middle, half, z0, z1):
    x, y = ((0, -1), (0, 1), (-1, 0), (1, 0))[side]
    parts.hull([(r * x - a * y, r * y + a * x, z) for r in (r0, r1) for a in (middle - half, middle + half) for z in (z0, z1)])


body.lathe(0, 0, [(12.5, -3.5), (12.7, -2.), (11.6, .2), (12.9, 2.1)], 16)
body.tube(0, 0, 11.9, 1.4, 3.1, 5.1, 16)
body.lathe(0, 0, [(.8, 3), (1.3, 5.6), (4., 5.3), (2.4, 7.7)], 8)
for side in range(4):
    for a in (-2.6, 2.6):
        outward(body, side, 9., 12.2, a, 1.4, 2.9, 9.7)
        outward(body, side, 5.8, 9.2, a, 2.2, 2.8, 4.3)
for row in range(4):
    people = Parts(underside=True)
    x, y = ((0, -1), (0, 1), (-1, 0), (1, 0))[row]
    for a in (-2.7, 2.7):
        px, py = 8.5 * x - a * y, 8.5 * y + a * x
        people.ring(px, py, .6, 1.9, 10.7, 12.5, 8)
        people.ring(px, py, 2.4, .2, 11., 12.3, 8)
        outward(people, row, 5.9, 9.7, a, 2., 4.3, 9.7)
        outward(people, row, 3.8, 6.5, a, 1.1, 5., 7.2)
    shape.views(car.row(row + 1), people)
