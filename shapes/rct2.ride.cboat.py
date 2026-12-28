from carkit import Car
from shapekit import Parts, Shape



def person(parts, x, lean, top):
    """Someone on a seat at x, with the head at lean."""
    parts.hull([(x + dx, y, 1.1) for dx in (-1.6, 1.6) for y in (-1.9, 1.9)]
               + [(lean + dx, y, top - 4.) for dx in (-1.5, 1.5) for y in (-1.2, 1.2)])
    parts.box(x - 6., x - 1.5, -1.8, 1.8, 0., 1.5)
    parts.ring(lean, 0, 1., 2.5, top - 5, top - 3.5, 8)
    parts.ring(lean, 0, 2.2, 1.2, top - 1.4, top, 8)


car = Car(Shape('rct2.ride.cboat'))
shape, body = car.shape, car.body
car.trough([(-20.7, 0., 3.1, 1.3, 1.6), (-15.5, 3.8, 1.1, 1.1, .7), (-9.6, 4.4, 1.6, 3.8, -1.2), (1.1, 4.6, 1.3, 5., -.7),
            (8.4, 3.8, 2., 4.2, -1.1), (15.9, 1.8, 2.9, 3.2, .7), (20.9, 1.1, 1.8, .3, 2.)])
for x in (-3., 6.8):
    body.box(x - 1.6, x + 1.6, -2.3, 2.3, .5, 1.4)

# For each picture of the stroke, for the front and the back paddler: the head, and the tip of the paddle
STROKE = ((((-5.3, 11.4), (-8., 6., -2.2)), ((4.7, 11.6), (2.2, -6.1, -1.8))),
          (((-3.9, 11.7), (-5.1, 6., -2.)), ((6.2, 12.), (5.1, -6., -2.))),
          (((-2.6, 11.8), (-1.7, 6.5, -2.)), ((6.7, 11.7), (8.6, -6.5, -2.6))),
          (((-3.4, 11.9), (.6, 10.3, 0.)), ((6., 11.9), (13.6, -9.3, 1.3))),
          (((-3.9, 11.4), (-4.3, 8.3, -2.3)), ((5.5, 12.2), (7.8, -7.4, -1.9))),
          (((-4.3, 11.8), (-10.1, 7.2, -2.2)), ((5., 12.2), (.6, -7.2, -2.2))))

for frame, crew in enumerate(STROKE, 1):
    people = Parts(underside=True)
    for seat, ((head, top), (x, y, z)) in zip((-2.5, 7.1), crew):
        person(people, seat, head, top)
        side = 1 if y > 0 else -1
        hand = head + (x - head) * .3, 1.4 * side, 6.3
        people.bar((head, 2 * side, top - 5.3), hand, 3.4, cut=True)
        people.bar(hand, (x, y, z), 1.5, cut=True)
    shape.views(car.row(frame), people)
