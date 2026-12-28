"""The geometry of the castle station huts, shared by the grey and the brown stone."""
from huts import huts
from shapekit import Parts

WALL = 15.6
RIM = 2.4
MERLON = 3


def battlements(parts, half, floor, top, merlons):
    """A low ledge round a sunken roof, with a merlon over each span of merlons along every side."""
    inner, ledge = half - RIM, top - MERLON
    for near, far in ((-half, -inner), (inner, half)):
        parts.box(near, far, -half, half, floor, ledge, cut=True)
        parts.box(-inner, inner, near, far, floor, ledge, cut=True)
        for a, b in merlons:
            parts.box(near, far, a, b, ledge, top, cut=True)
            if max(a, -inner) < min(b, inner):
                parts.box(max(a, -inner), min(b, inner), near, far, ledge, top, cut=True)
    return parts


def keep(floor, top):
    merlons = [(-WALL, -10.5), (-8.5, -4.2), (-2.2, 2.2), (4.2, 8.5), (10.5, WALL)]
    return battlements(Parts().box(-WALL, WALL, -WALL, WALL, 0, floor, cut=True), WALL, floor, top, merlons)


def castle(name):
    entrance = keep(34, 39).tower([(8.7, 34), (8.7, 51.5)], cut=True).tower([(10, 51.5), (10, 60)], cut=True)
    entrance.tower([(10, 60), (8.5, 64.5)], cut=True)
    battlements(entrance, 8.5, 64.5, 69, [(-8.5, -4.8), (-1.8, 1.8), (4.8, 8.5)])
    return huts(name, entrance, keep(43, 47.5), Parts().box(-10.2, 10.2, -10.2, 10.2, 51, 61), door=(WALL, WALL, 7.5, 30))
