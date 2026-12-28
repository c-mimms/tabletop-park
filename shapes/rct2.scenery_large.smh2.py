"""Log cabin with a chimney pipe, three barrels, a hitching rail, a trestle and a well that stands at an angle."""
from shapekit import Parts, Shape

shape = Shape('rct2.scenery_large.smh2')
parts = Parts()
parts.box(7.2, 38.6, -3.8, 26.7, .6, 24.)
parts.gable(6.6, 38.8, -6., 29.8, 19.7, 32., along='x')
parts.bar((.5, 13.6, 30.5), (38.4, 13.6, 30.5), 1.5)
parts.bar((24.3, 18.8, 25.), (24.3, 18.8, 39.), 2.)
parts.tube(24, 19, 1.9, 1, 38, 42, sides=6)
parts.hull([(24.6 + a, 19.6 + b, 42.) for a in (-1.6, 1.6) for b in (-1.6, 1.6)] + [(24.6, 19.6, 46.5)])
for x, y in ((48.5, 6.5), (43.6, 17.5), (45.4, 29.5)):
    parts.lathe(x, y, [(5, 0), (6.2, 5), (5, 11)], sides=10)


def well(along, across, z):
    return -9.2 + across - along, 36.5 + across + along, z


parts.hull([well(a, b, z) for a in (-4., 4.) for b in (-3., 3.) for z in (.9, 9.)])
parts.hull([well(a, b, z) for a in (-3.5, 3.5) for b in (-1., 1.) for z in (9., 14.)])
parts.hull([well(a, b, 13.1) for a in (-4.3, 4.3) for b in (-3.5, 3.5)] + [well(a, 1., 18.1) for a in (-4.3, 4.3)])
parts.panel([(-0., -.5, 5.7), (-21.1, 5.5, 5.7), (-21.1, 5.5, 16.), (-0., -.5, 16.)])
parts.panel([(10.5, 33., .8), (23., 33., .8), (23., 28.2, 12.3), (10.5, 28.2, 12.3)])
shape.tiles(parts)
