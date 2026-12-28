"""Space station huts: round windows, red edges and a low stepped roof. The entrance has a sign box with its own roof."""
from huts import huts
from covers import covers
from shapekit import Parts

WALL = 15.6


def walls(top):
    return Parts().box(-WALL, WALL, -WALL, WALL, 0, top, cut=True)


def windows_behind():
    """What the back pictures show through the windows of the two walls without a door."""
    out = Parts()
    for way in (1, -1):
        out.panel([(x, way * (WALL - .3), z) for x, z in ((-WALL + 2, 4), (WALL - 2, 4), (WALL - 2, 30), (-WALL + 2, 30))])
        out.parts[-1].facets = [f for f in out.parts[-1].facets if f[0][1] * way > .9]
    return out


entrance = walls(36.5).tower([(WALL, 36.5), (11.5, 40.3), (10, 40.5)]).tower([(10, 40.5), (10, 49.5)])
entrance.tower([(11, 49.5), (11, 50.8), (7.5, 54.5), (2.5, 56), (0, 56.3)])
way_out = walls(33).tower([(WALL, 33), (11.5, 37), (8, 37.5), (3, 39.6), (0, 40)])
shape = huts('rct2.station.space', entrance, way_out, Parts().box(-10.2, 10.2, -10.2, 10.2, 40, 49.5),
             door=(WALL, WALL, 7.5, 30), behind=windows_behind())
shape.views([f'o{9 + view}' for view in range(4)], shape.pictures['o1/0'][2])
covers(shape, (16, 25), (13, 26), (8, 29.5), (0, 30), rise=16)
