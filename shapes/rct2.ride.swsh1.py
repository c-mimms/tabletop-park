import numpy as np

from shapekit import Parts, Shape, tilt

shape = Shape('rct2.ride.swsh1')
AXLE = 107.7
STEP = -5


def image(swing):
    return 18 * (swing if swing >= 0 else 9 - swing)


def swung(degrees):
    return tilt(degrees, (0, 0, AXLE))


ship = Parts()
ship.hull([(x, y, z) for x in (-30, 30) for y, z in ((-8.7, 25), (8.7, 25), (-8.7, 15), (8.7, 15), (-5, 10), (5, 10))])
for e in (-1, 1):
    ship.hull([(30 * e, y, z) for y, z in ((-8.7, 25), (8.7, 25), (-8.7, 15), (8.7, 15), (-5, 10), (5, 10))]
              + [(40 * e, y, z) for y, z in ((-6.5, 26), (6.5, 26), (-3, 11.5), (3, 11.5))]
              + [(46 * e, y, z) for y in (-2, 2) for z in (17, 27)])
    ship.hull([(x * e, y, z) for y in (-2, 2) for x, z in ((44, 20), (48, 20), (45, 33), (50, 33))])
    ship.hull([(x * e, y, z) for y in (-3, 3) for x, z in ((45, 31), (54, 30), (46, 39), (52, 40))], cut=True)
    near, far = [lambda t, y=y: ((37 * t) * e, y * (7.5 - t), AXLE + (26 - AXLE) * t) for y in (e, -e)]
    ship.bar(near(0), near(1), 1.6).bar(far(0), far(1), 1.6)
    zigzag = [near(0), far(.25), near(.48), far(.75), near(.94)]
    for a, b in zip(zigzag, zigzag[1:]):
        ship.bar(a, b, 1)
ship.bar((0, -7.5, AXLE), (0, 7.5, AXLE), 4)
ship.box(-1.5, 1.5, -1.5, 1.5, 24, 86)
ship.ring(0, 0, 5.5, 7, 60, 73, 10)
ship.bar((0, -12.5, 57), (0, 12.5, 57), 2)

for swing in range(-9, 10):
    turn = swung(STEP * swing)
    here, back = image(swing), image(-swing)
    shape.views([f'o{3 + here}', f'o{12 + here}', f'o{3 + back}', f'o{12 + back}'], ship.moved(turn))
    for row in range(4):
        for end in (0, 1):
            x, y, _ = turn(np.array([[(8 * row - 34) * (1 - 2 * end), 0, 24]]))[0]
            for view, first in enumerate((3 + here, 12 + here, 3 + back, 12 + back)):
                shape.picture(f'o{first + 1 + 2 * row + (end ^ view >> 1)}', view, Parts().stand(x, y))

for y, images in ((1, ['g21995', 'g21997', 'g21994', 'g21996']), (-1, ['g21994', 'g21996', 'g21995', 'g21997'])):
    frame = Parts()
    frame.hull([(4 * np.cos(a), y * d, 106.5 + 4.5 * np.sin(a)) for a in np.arange(8) * np.pi / 4 for d in (8, 12.5)])
    for x in (-1, 1):
        frame.bar((56 * x, 14.5 * y, 8), (0, 10.5 * y, 106.5), 3)
        frame.box(56 * x - 5, 56 * x + 5, 14.5 * y - 2.5, 14.5 * y + 2.5, 1, 9)
    shape.views(images, frame)
