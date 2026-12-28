"""House: a bay window at the front, a small roof over each door and a path from each door."""
from shapekit import Parts, Shape

shape = Shape('rct2.scenery_large.shs2')
parts = Parts()
G, X0, X1, Y0, Y1, EAVE = 0., 14., 55.5, -14., 45.8, 64.9
parts.box(X0, X1, Y0, Y1, G, EAVE)
parts.gable(X0 - 2.4, X1 + 2.4, Y0 - 1.2, Y1 + 1.2, EAVE, 77.5, along='y')
parts.box(32.5, 36.2, Y0, Y1, 75, 80.)
bay = [(X0, 10.), (3., 16.1), (3., 36.5), (X0, 42.9)]
parts.prism(bay, G, 24.)
parts.hull([(x, y, 24.2) for x, y in bay] + [(X0, 20., 43.), (X0, 34., 43.)])
parts.hull([(X0, y, z) for y in (-9., 9.1) for z in (27, 32.)] + [(1.8, y, 27.) for y in (-9., 9.1)])
parts.hull([(X1, y, z) for y in (24., 38.9) for z in (27, 31.)] + [(63., y, 27.) for y in (24., 38.9)])
parts.box(26.5, 37., 20., 31., 65, 84.)
parts.box(27.5, 40., 19.5, 29.2, 85.5, 91.2)
parts.tube(31.4, 23., 1.4, 1, 91., 97.5, sides=6)
parts.tube(30.6, 25.1, 1.6, 1, 91., 97.6, sides=6)
parts.panel([(X1, 22.7, G), (105., 22.7, G), (105., 38.2, G), (X1, 38.2, G)])
parts.panel([(-15.8, -6.8, G), (X0, -6.8, G), (X0, 8.8, G), (-15.8, 8.8, G)])
shape.tiles(parts)
