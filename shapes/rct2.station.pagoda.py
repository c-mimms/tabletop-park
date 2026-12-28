"""Pagoda station huts: timber posts, hipped shingle roofs and a spire. The entrance has a second roof over the sign."""
from huts import huts
from covers import covers
from shapekit import Parts

WALL = 15.3
EAVE = 16


def walls(top):
    return Parts().box(-WALL, WALL, -WALL, WALL, 0, top, cut=True)


def windows_behind():
    """What the back pictures show through the windows of the two walls without a door."""
    out = Parts()
    for way in (1, -1):
        out.panel([(x, way * (WALL - .3), z) for x, z in ((-9, 8), (9, 8), (9, 30), (-9, 30))])
        out.parts[-1].facets = [f for f in out.parts[-1].facets if f[0][1] * way > .9]
    return out


entrance = walls(35).tower([(EAVE, 35), (EAVE, 36.2), (10, 41), (8, 42)], cut=True)
entrance.tower([(10, 40), (10, 49.5)])
entrance.tower([(10.8, 49.5), (10.8, 50.8), (5.5, 54.5), (2, 58)], cut=True)
entrance.lathe(0, 0, [(2.6, 56), (2.3, 74), (1.8, 86), (.6, 89), (.5, 96)], sides=8)
way_out = walls(33).tower([(EAVE, 33), (EAVE, 34.2), (8, 39), (2, 43)], cut=True)
way_out.lathe(0, 0, [(2.3, 41), (2.5, 48), (1.6, 52), (.6, 54), (.5, 63)], sides=8)
shape = huts('rct2.station.pagoda', entrance, way_out, Parts().box(-10.2, 10.2, -10.2, 10.2, 39.5, 49.5),
             door=(WALL, WALL, 4, 29), behind=windows_behind())
shape.views([f'o{9 + view}' for view in range(4)], shape.pictures['o1/0'][2])
covers(shape, (16, 28), (8, 30.5), (0, 39), rise=10)
