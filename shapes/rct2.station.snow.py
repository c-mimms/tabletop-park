"""Snow station huts: an ice-block barrel vault that runs through the doors, with a domed round sign on the entrance."""
from huts import huts
from covers import covers
from shapekit import Parts

END = 15.8
ARCH = [(16, 0), (16, 25), (13.5, 31.5), (9, 36.5), (4.5, 39), (0, 40)]
RADIUS = 12.8


def vault():
    outline = ARCH + [(-y, z) for y, z in ARCH]
    return Parts().hull([(x, y, z) for x in (-END, END) for y, z in outline], cut=True)


def board():
    parts = Parts().ring(0, 0, RADIUS + .2, RADIUS + .2, 44.5, 54, sides=16)
    parts.parts[0].facets = [f for f in parts.parts[0].facets if abs(f[0][2]) < .5]
    return parts


entrance = vault().ring(0, 0, RADIUS, RADIUS, 36, 54.3, sides=16, cut=True)
entrance.lathe(0, 0, [(12.6, 54.3), (11.8, 59), (9.6, 63.5), (5.6, 67.5), (0, 69.8)], sides=16)
shape = huts('rct2.station.snow', entrance, vault(), board(), door=(END, 16, 6, 29),
             windows=(14, 14.3, 8, 27))
for image in ('o1/0', 'o9/0'):
    for way in (1, -1):
        shape.pictures[image][2].panel([(way * 14.3, y, z) for y, z in ((-8, 28.5), (8, 28.5), (8, 34), (-8, 34))], cut=False)
covers(shape, (16, 15), (14.5, 23), (10, 30), (5, 33.5), (0, 34.5))
