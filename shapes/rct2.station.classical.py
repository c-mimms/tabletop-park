"""Classical station huts: colonnades under a cross-gabled roof. The entrance carries a smaller storey with the sign."""
from huts import huts
from covers import covers
from shapekit import Parts

WALL = 15.2
CORNICE = 36
BLOCK = 10.2


def cross(parts, half, eave, ridge):
    for along in 'xy':
        parts.gable(-half, half, -half, half, eave, ridge, along=along)
    return parts


def hut():
    return cross(Parts().box(-WALL, WALL, -WALL, WALL, 0, CORNICE, cut=True), WALL + .1, CORNICE, 44.2)


def board():
    parts = Parts().box(-BLOCK - .2, BLOCK + .2, -BLOCK - .2, BLOCK + .2, 43, 50.5)
    parts.parts[0].facets = [f for f in parts.parts[0].facets if abs(f[0][2]) < .5]
    return parts


entrance = hut().box(-BLOCK, BLOCK, -BLOCK, BLOCK, 38, 52.5)
cross(entrance, BLOCK, 52.5, 59)
shape = huts('rct2.station.classical', entrance, hut(), board(), door=(WALL, WALL, 6, 31),
             windows=(13, 13, 1, 31))
covers(shape, (16, 29), (0, 37), rise=16)
