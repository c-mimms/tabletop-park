"""Mine hut on a railed deck, with a pipe, steps, a wheel, a big cask, three barrels and a piece of track."""
import numpy as np

from shapekit import Parts, Shape

shape = Shape('rct2.scenery_large.smh1')
parts = Parts()
DX0, DX1, DY0, DY1, LOW, RAIL = 11.5, 47.5, -15.8, 27.5, 8., 17.8
X0, X1, Y0, Y1, EAVE = 19.6, 41.7, -3.4, 22.4, 33.1
parts.box(DX0, DX1, DY0, DY1, 5.5, LOW)
for x in (DX0 + 2, DX1 - 2):
    for y in (DY0 + 2, DY1 - 2):
        parts.box(x - 2, x + 2, y - 2, y + 2, .8, 8.)
for a, b in (((DX0, DY0), (DX1, DY0)), ((DX1, DY0), (DX1, DY1)), ((DX1, DY1), (DX0, DY1)), ((DX0, DY1), (DX0, DY0))):
    parts.fence([(*a, LOW), (*b, LOW), (*b, RAIL), (*a, RAIL)])
parts.box(X0, X1, Y0, Y1, 10, EAVE)
parts.gable(X0 - .2, X1 + .2, Y0 - .5, Y1 + .5, EAVE, 50.1, along='y')
parts.bar((25.8, 8., 40), (17.2, 8., 53.3), 2)
parts.box(17.6, 20.2, 5.7, 8.2, 48.5, 54.4)
parts.panel([(47.8, 28, 11.), (31.3, 28, 11.), (31.3, 37., .2), (47.8, 37., .2)])
parts.panel([(16.4, -12.5, 11), (43., -12.5, 11), (43., -4., 31.), (16.4, -4., 31.)])
R, LONG, CX, CY = 6.2, 12.4, 7.8, 39.8
parts.hull([(CX + s * LONG / 2, CY + R * np.cos(t), 0. + (1 + np.sin(t)) * R / .8) for s in (-1, 1) for t in np.arange(10) * np.pi / 5])
for x, y in ((2., -5.), (-10.1, -9.4), (-9.8, 2.6)):
    parts.lathe(x, y, [(4.5, 0.), (6.8, 6.5), (4.5, 11.2)], sides=10)
parts.panel([(-12.5, 47.7, 1.3), (14.9, 12.3, 1.3), (-9.5, 1.3, 1.3), (-18.1, 30., 1.3)])
shape.tiles(parts)
