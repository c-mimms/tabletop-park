"""Motion simulator: a cabin on legs that tips and heaves, beside a stair that stays still."""
import numpy as np

from shapekit import Parts, Shape, tilt

MIDDLE = np.array((16, 16, 0))
STEPS = range(1, 7)
POSES = ([(0, 0, 0, 0, 0, 0)] * 4
         + [(0, 0, 0, x, 0, z) for x, z in ((-2.3, 1.4), (-4, 2.6), (-5.4, 3.7), (-6.3, 4.5), (-7.1, 5.2), (-7.6, 5.6), (-8, 5.9))]
         + [(0, -4.4 * n, 0, -8 + .65 * n, .4, 6 - .27 * n) for n in STEPS]
         + [(0, 4.8 * n, 0, -8 - .8 * n, 0, 6.3 - .2 * n) for n in STEPS]
         + [(4.5 * n, 0, 0, -8, -.7 * n, 6.2 - .27 * n) for n in STEPS]
         + [(-4.5 * n, 0, 0, -8, .75 * n, 6.2 - .23 * n) for n in STEPS])

shape = Shape('rct2.ride.simpod')


def cabin():
    parts = Parts(underside=True)
    parts.hull([(x, y, z) for x, z in ((-19.3, 20.8), (-19.3, 25.9), (-16.2, 34.6), (19.3, 33.4), (19.3, 16.5), (-12., 16.5)) for y in (-11.8, 11.6)])
    return parts


def posed(pose):
    """Turned round x, y and z in degrees, then moved."""
    turns = [tilt(degrees, (0, 0, 27), axis) for axis, degrees in zip('xyz', pose)]

    def change(points):
        for turn in turns:
            points = turn(points)
        return points + np.array(pose[3:])
    return change


def ride(pose):
    change = posed(pose)
    parts = cabin().moved(change)
    for y in (-3.5, 3.4):
        parts.hull([(x, y + e, z) for x in (-13., 11.) for e in (-2.2, 2.2) for z in (2.8, 5.8)])
    for x in (-11.3, 6.):
        parts.hull([(x + e, y, z) for e in (-1.2, 1.2) for y in (-5.5, 3.) for z in (2.3, 4.)])
        parts.bar((x, -3., 3.3), change(np.array((x * .4, 0, 19.2))), 3.)
    return parts.moved(lambda p: p + MIDDLE)


for frame, pose in enumerate(POSES):
    shape.views([f'o{3 + 4 * frame + view}' for view in range(4)], ride(pose))

stairs = Parts()
stairs.panel([(12.9, 26.6, 16.6), (28.8, 26.6, 16.6), (28.8, 39.4, 16.6), (12.9, 39.4, 16.6)])
stairs.panel([(28.5, 29., 18.1), (37.7, 29., 1.6), (37.7, 40.9, 1.6), (28.5, 40.9, 18.1)])
stairs.bar((25.5, 28.5, 5.4), (25.5, 28.5, 23.6), 1.2, cut=True)
stairs.bar((25.4, 31.6, 26.), (37.5, 31.6, 11.9), 1.3, cut=True)
stairs.bar((34.8, 29.2, 4.7), (34.8, 29.2, 10.9), 1.2, cut=True)
stairs.bar((31.2, 28.5, 7.8), (31.2, 28.5, 18.2), 1.2, cut=True)
shape.views([f'g{22154 + view}' for view in range(4)], stairs)

rails = Parts()
for x, low, high in ((14.2, 3.1, 24.9), (27.1, 3.1, 24.9), (32.4, 10.1, 17.5), (38.3, 3.1, 11.8)):
    rails.bar((x, 37.6, low), (x, 37.6, high), 1.5, cut=True)
rails.bar((13.9, 31.1, 3.5), (13.9, 31.1, 24.3), 1.5, cut=True)
for z in (21.4, 24.):
    rails.bar((13.2, 37.4, z), (27.5, 37.4, z), 1.7, cut=True)
    rails.bar((13.2, 33.6, z), (13.2, 38.4, z), .7, cut=True)
rails.bar((24.4, 37.9, 26.1), (37.9, 37.9, 12.), 1.4, cut=True)
shape.views([f'g{22158 + view}' for view in range(4)], rails)
