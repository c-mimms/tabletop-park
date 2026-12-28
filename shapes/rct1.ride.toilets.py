"""Restroom: a small stone hut with a tiled gable roof, slit windows under the eaves and one open doorway."""
from shapekit import Parts, Shape

WALL, BACK, EAVE, RIDGE, TOP = 14.2, 11.5, 26, 35, 19.5
LEFT, RIGHT = 6, -4

house = Parts()
house.box(-BACK, WALL, -WALL, WALL, 0, EAVE, cut=True)
for y0, y1 in ((-WALL, RIGHT), (LEFT, WALL)):
    house.box(-WALL, -BACK + .1, y0, y1, 0, EAVE, cut=True)
house.box(-WALL, -BACK + .1, RIGHT - .1, LEFT + .1, TOP, EAVE, cut=True)
house.hull([(x, y, z) for x in (-WALL, WALL) for y, z in ((-WALL, EAVE - .1), (WALL, EAVE - .1), (0, RIDGE - 1.5))], cut=True)
for side in (-1, 1):
    house.hull([(x, y, z) for x in (-16, 16) for y, z in ((side * 16, 25.5), (side * 16, 27), (0, RIDGE - 1.5), (0, RIDGE))], cut=True)

shape = Shape('rct1.ride.toilets')
shape.views(['o5', 'o8', 'o7', 'o4'], house)
shape.picture('o6', 1, house)
shape.picture('o3', 2, house)
