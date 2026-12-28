"""Terraced house: a bay window at the front, a lower wing with stairs at the back."""
from shapekit import Parts, Shape

shape = Shape('rct2.scenery_large.shs1')
parts = Parts()
G = 2.1
parts.box(-6.4, 34.3, -17.2, 47.9, G, 64.)
parts.gable(-8.6, 37.2, -17.6, 48.6, 62.5, 80.9, along='y')
parts.box(12.6, 16.2, -8.2, 47.2, 79., 83.3)
parts.box(35.4, 53.8, 11.3, 47.9, G, 50.1)
parts.gable(30., 52.5, 11.4, 47.8, 52.1, 61.6)
parts.prism([(-6.2, 18.), (-13.2, 22.7), (-13.2, 38.1), (-6.2, 45.)], G, 61.)
parts.hull([(x, y, z) for x, y in ((.1, 14.6), (-9.6, 14.6), (-15.9, 21.), (-15.9, 38.), (-9.6, 46.5), (.1, 46.5)) for z in (60.4, 63.)] + [(.1, 32., 78.), (-7., 32., 75.)])
parts.box(-13.3, -6., -13.3, -4.5, G, 4.5)
for x0, x1, y0, y1, z0, z1 in ((9.5, 21.4, -17., -8., 64., 93.2), (41.5, 51.2, 25.8, 33.1, 50., 71.7)):
    parts.box(x0 + 0., x1 - 0., y0 + 0., y1 - 0., z0, z1 - 6.)
    parts.box(x0, x1, y0, y1, z1 - 6., z1)
    for y in (y0 + 2.8, y1 - 2.8):
        parts.tube((x0 + x1) / 2, y, 1.3, 1, z1, z1 + 9, sides=6)
parts.hull([(54., y, z) for y in (29.3, 43.1) for z in (G, 30.)] + [(75.4, y, z) for y in (29.3, 43.1) for z in (G, 6.1)])
parts.hull([(x, y, z) for y in (44.9, 48.5) for x, z in ((52.6, G), (79.5, G), (79.5, 20.4), (72., 20.4), (52.6, 37.))])
parts.panel([(77.6, 29.1, 3.7), (53.8, 29.1, 29.1), (53.8, 29.1, 40.), (77.6, 29.1, 17.1)])
shape.tiles(parts)
