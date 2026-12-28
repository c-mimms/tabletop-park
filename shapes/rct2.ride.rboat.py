from carkit import Car
from shapekit import Parts, Shape

shape = Shape('rct2.ride.rboat')
boat = Car(shape)

# x, half width at the rim, height of the rim, half width and height of the bottom
RIBS = ((11.3, 6, 4, 4.8, -.7), (6, 7.2, 3.6, 5.6, -.8), (0, 7.2, 3.4, 5.4, -.8), (-4, 6.2, 3.5, 4.2, -.6),
        (-8, 3.8, 3.8, 2, .2), (-11.7, .5, 4.4, .2, 1.8))
THICK = .9

for (xa, wa, ta, ba, fa), (xb, wb, tb, bb, fb) in zip(RIBS, RIBS[1:]):
    boat.body.hull([(x, y * s, z) for x, w, b, f in ((xa, wa, ba, fa), (xb, wb, bb, fb)) for s in (-1, 1)
                    for y, z in ((b, f), (b + (w - b) * .3, f + 1.2))])
    for s in (-1, 1):
        boat.body.hull([(x, y * s, z) for x, w, t, b, f in ((xa, wa, ta, ba, fa), (xb, wb, tb, bb, fb))
                        for y, z in ((b, f), (w, t), (max(w - THICK, 0), t), (max(b - THICK, 0), f + .6))])
boat.body.hull([(x, y * s, z) for x in (10.5, 11.3) for s in (-1, 1) for y, z in ((4.8, -.7), (6, 4))])
for x0, x1, half in ((7.4, 10.5, 5.7), (-1.9, 2, 6.2)):
    boat.body.box(x0, x1, -half, half, 1.7, 2.6)


def person(parts, x, lean, top):
    """Someone on a seat at x, with the head at lean."""
    parts.hull([(x + dx, y, 2.2) for dx in (-1.6, 1.6) for y in (-2.4, 2.4)]
               + [(lean + dx, y, top - 4.8) for dx in (-1.4, 1.4) for y in (-2.6, 2.6)])
    parts.ring(lean, 0, 1.7, 2.2, top - 4.8, top - 2.6, 8)
    parts.ring(lean, 0, 2.2, 1.2, top - 2.6, top, 8)


# For each picture of the stroke: the rower's head, the hands, and the ends of the oars
STROKE = (((1.7, 12.6), (7, 4.6), (-1.6, 12.7, 1.6)), ((.5, 12.9), (4.7, 6.5), (1, 11.9, .5)),
          ((-.3, 12.6), (2.8, 7.9), (2.3, 11.4, -.4)), ((-1.2, 12.7), (1.4, 6.8), (3.6, 11.4, .7)),
          ((-1.8, 12.3), (-.8, 4.5), (6.8, 13.4, 1.3)), ((-.4, 12.5), (1.2, 4), (4.2, 14.2, 2)),
          ((.4, 12.5), (3.4, 3.9), (1.4, 14.2, 2)))

for frame, ((head, top), (hand, up), (x, y, z)) in enumerate(STROKE, 1):
    people = Parts(underside=True)
    person(people, 8.8, 8.8, 13.3)
    for side in (-1.3, 1.3):
        people.box(3.8, 7.2, side - 1, side + 1, .6, 3)
    person(people, .7, head, top)
    for side in (-1, 1):
        people.bar((head, 2.8 * side, top - 5.6), (hand, 3 * side, up), 1.5, cut=True)
        people.bar((hand, 3 * side, up), (x, y * side, z), 1.9, cut=True)
    shape.views(boat.row(frame), people)
