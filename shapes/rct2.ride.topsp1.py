"""Top spin: a long bench between two arms, on a tripod at each end. The arms and the bench turn separately."""
import numpy as np

from shapekit import Parts, Shape, tilt

PIVOT, SEAT = 53.5, (0, 0, -7)

shape = Shape('rct2.ride.topsp1')


def disc(z, r, high, y0, y1, sides=8, x=0):
    a = (np.arange(sides) + .2) * 2 * np.pi / sides
    return [(x + r * np.cos(t), y, z + high * np.sin(t)) for t in a for y in sorted((y0, y1))]


def bench():
    parts = Parts(underside=True)
    parts.hull([(x, y, z) for x, z in ((-5.1, 8.3), (5.1, 8.3), (5.1, 17.), (0, 17.), (-5.1, 11.2)) for y in (-21.2, 21.2)])
    parts.hull([(x, y, z) for x, z in ((.5, 14.), (5., 14.), (2.2, 19.3), (.5, 19.3)) for y in (-20.1, 20.1)])
    for y in range(-18, 19, 4):
        parts.hull([(x, y + s * w, z) for x, z, w in ((.9, 18., 1.3), (3.9, 18., 1.3), (.3, 22., 1.3), (1.1, 22., 1.3)) for s in (-1, 1)])
    return parts


def rider(y):
    parts = Parts(underside=True)
    for s in (-1, 1):
        parts.hull([(x, y + s * 1.5 + t * w, z) for x, z, w in ((-4., 14.5, 2.), (0., 14.5, 2.), (-.7, 17.8, 2.), (.4, 17.8, 2.), (-1.9, 23.1, 2.6), (.7, 23.1, 2.6)) for t in (-1, 1)])
        parts.hull([(x, y + s * 2.6 + t * 1.6, z) for x, z in ((-6.4, 14.2), (-6.4, 11.2), (-4.8, 11.2), (-1.3, 14.2)) for t in (-1, 1)])
    return parts


SEAT_X, SEAT_Z = .1, 14.6
seat, people = bench(), [rider(y) for y in (14.9, 5., -4.9, -14.9)]
for s in range(16):
    turn = tilt(360 / 16 * s, (SEAT_X, 0, SEAT_Z))
    whole, them = seat.moved(turn), [p.moved(turn) for p in people]
    for view in range(4):
        shape.picture(f'o{3 + view * 16 + s}', view, whole, at=SEAT)
        for i, p in enumerate(them):
            shape.picture(f'o{3 + view * 16 + s + 76 * (i + 1)}', view, p, at=SEAT)
for k in range(3):
    for view in range(4):
        shape.picture(f'o{67 + view * 3 + k}', view, seat, at=SEAT)
        for i, p in enumerate(people):
            shape.picture(f'o{67 + view * 3 + k + 76 * (i + 1)}', view, p, at=SEAT)

arms = Parts(underside=True)
arms.hull([(x, y, z) for x in (-2.2, 2.2) for y in (-21., 21.) for z in (49.8, 58.)])
for s in (-1, 1):
    arms.hull([(x, s * y, z) for x in (-4.1, 4.1) for y in (21.1, 23.3) for z in (9.2, 85.9)])
    arms.hull([(x, s * y, z) for x in (-7.9, 7.9) for y in (20., 24.4) for z in (86.5, 96.2)])
    arms.hull(disc(PIVOT, 5.8, 7.1, s * 19.6, s * 27.4))
for a in range(48):
    turned = arms.moved(tilt(-360 / 48 * a, (0, 0, PIVOT)))
    for view in range(4):
        n = (a if view < 2 else -a % 48) + (view & 1) * 48
        shape.picture(f'o{383 + n}', view, turned, beside=f'o{479 + n}')

for s, pictures in ((-1, ('o575', 'o577', 'o576', 'o578')), (1, ('o576', 'o578', 'o575', 'o577'))):
    stand = Parts()
    stand.hull(disc(49.5, 2., 3.2, s * 26.5, s * 29.5))
    stand.hull([(x, s * y, z) for x in (-4.6, 4.6) for y in (24.5, 29.5) for z in (2.2, 13.6)])
    stand.hull([(x, s * y, z) for x in (-4.2, 4.2) for y in (24.6, 28.2) for z in (14., 48.5)])
    for e in (-1, 1):
        stand.bar((e * 4.2, s * 26.9, 45.9), (e * 18.8, s * 35.2, 4.4), 2.1)
        stand.bar((e * 14.9, s * 34., 12.8), (e * 5.2, s * 29.5, 4.8), 1.4)
        stand.hull([(e * x, s * y, z) for x, y in ((16.2, 36.1), (18.1, 32.9), (22.4, 36.1), (18.1, 39.1)) for z in (2.2, 5.)])
    shape.views(pictures, stand)
