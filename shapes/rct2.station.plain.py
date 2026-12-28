"""Plain station huts: stone walls, a tiled roof, and a small spire on the entrance."""
from huts import huts
from shapekit import Parts

WALL = 15.4
ROOF = [(15.8, 34.5), (15.8, 36), (10.2, 41)]


def walls():
    return Parts().box(-WALL, WALL, -WALL, WALL, 0, 34.5, cut=True)


entrance = walls().tower(ROOF, cut=True).tower([(10.2, 41), (10.2, 50)]).tower([(11, 50), (4.4, 61), (0, 79)])
way_out = walls().tower([(15.8, 34.5), (15.8, 36), (0, 52)])
shape = huts('rct2.station.plain', entrance, way_out, Parts().box(-10.4, 10.4, -10.4, 10.4, 40, 50),
             door=(WALL, WALL, 4, 31), behind=Parts().tower(ROOF, cut=True))
