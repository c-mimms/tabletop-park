"""Abstract station huts: a glass house on a steel frame, with an eight-sided sign drum on the entrance.

The game draws the inside, the outside and the coloured glass of each as separate pictures."""
from covers import covers
from shapekit import Parts, Shape

EAVE, RIDGE = 40, 47.3


def house(size, top):
    return [(x, y, z) for x in (-size, size) for y, z in ((-size, 0), (size, 0), (-size, top), (size, top), (0, top + RIDGE - EAVE))]


inside = Parts().lining(house(15.6, EAVE - .4))
way_out = Parts().hull(house(16, EAVE), cut=True)
entrance = Parts().hull(house(16, EAVE), cut=True).ring(0, 0, 8.5, 10.5, 45, 51.5, 8, cut=True)
entrance.ring(0, 0, 12.2, 12.2, 51.5, 60, 8).tube(0, 0, 10.4, 1.4, 60, 68, 8)

shape = Shape('rct2.station.abstract')
for first, parts, glass in ((1, inside, 17), (5, entrance, 21), (9, inside, 25), (13, way_out, 29)):
    shape.views([f'o{first + v}' for v in range(4)], parts)
    shape.views([f'o{glass + v}' for v in range(4)], parts, overlay=True)
shape.views(['sign'] * 4, Parts().ring(0, 0, 12.4, 12.4, 51, 60.5, 8), overlay=True)
covers(shape, (16, 29), (0, 36.5), first=33, glass=45, rise=10)
