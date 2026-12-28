"""Colonnade: a square stone frame on five columns a side."""
from shapekit import Parts, Shape

shape = Shape('rct2.scenery_large.scln')
parts = Parts()
MIDDLE, HALF, DEEP, UNDER, TOP, STEP, THICK, FOOT = 16.2, 28.7, 10.5, 28.3, 35.3, 12.4, 2.6, 3.8
a, b = MIDDLE - HALF, MIDDLE + HALF
parts.box(a, b, a, a + DEEP, UNDER, TOP)
parts.box(a, b, b - DEEP, b, UNDER, TOP)
parts.box(a, a + DEEP, a + DEEP, b - DEEP, UNDER, TOP)
parts.box(b - DEEP, b, a + DEEP, b - DEEP, UNDER, TOP)
for i in range(-2, 3):
    for j in range(-2, 3):
        if 2 in (abs(i), abs(j)):
            x, y = MIDDLE + i * STEP, MIDDLE + j * STEP
            parts.box(x - THICK, x + THICK, y - THICK, y + THICK, 3, UNDER)
            parts.box(x - FOOT, x + FOOT, y - FOOT, y + FOOT, 0, 3)
shape.tiles(parts)
