"""Flower beds: an edging of stone or earth, with see-through flowers in upright rows that cross."""
from shapekit import Parts, Shape

STEP = 8


def bed(name, edge, inset, flowers, half_width=16, centre=0):
    shape, parts = Shape(name), Parts()
    parts.box(centre - half_width, centre + half_width, centre - half_width, centre + half_width, 0, edge)
    a = half_width - inset
    for across in range(-2 * a + STEP // 2, 2 * a, STEP):
        half = a - abs(across) / 2
        middle = across / 2
        for side in (1, -1):
            low = [(middle - half, side * (middle + half)), (middle + half, side * (middle - half))]
            parts.panel([(x + centre, y + centre, z) for z, line in ((edge, low), (flowers, low[::-1])) for x, y in line], cut=True)
    shape.views(('o0', 'o1', 'o2', 'o3'), parts)
    return shape
