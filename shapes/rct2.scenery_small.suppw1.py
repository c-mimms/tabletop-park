"""Steel frame that leans on a slope to an upright back."""
from shapekit import Parts, Shape

shape = Shape('rct2.scenery_small.suppw1')
parts = Parts()
WIDTH, TOP, SIDE = 2.5, 94.6, 14.9


def front(z):
    return SIDE - 2 * SIDE * z / TOP


for y in (-SIDE, SIDE):
    parts.bar((SIDE, y, 0), (-SIDE, y, TOP), WIDTH)
    parts.bar((-SIDE, y, 0), (-SIDE, y, TOP), WIDTH)
    for low in (0, 32):
        parts.bar((front(low), y, low), (-SIDE, y, low + 32), WIDTH - .1)
        parts.bar((-SIDE, y, low), (front(low + 32), y, low + 32), WIDTH - 1.6)
    for z in (32, 64):
        parts.bar((-SIDE, y, z), (front(z), y, z), WIDTH - .3)
for z in (32, 64, TOP):
    parts.bar((-SIDE, -SIDE, z), (-SIDE, SIDE, z), WIDTH - .3)
for z in (32, 64):
    parts.bar((front(z), -SIDE, z), (front(z), SIDE, z), WIDTH - .1)
shape.views(('o0', 'o1', 'o2', 'o3'), parts)
