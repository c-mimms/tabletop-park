"""Merry-go-round: a round base and a round striped roof, with horses on poles circling between them."""
import numpy as np

from shapekit import Parts, Shape

shape = Shape('rct2.ride.mgr1')
STEP = 360 / 128
FRONT = 48.5
RIDER_FIRST, RIDER_PICTURES = 13, 68
POST_AHEAD = 5.4
FLOOR, EAVE, RIM = 13, 33, 41.5


def seat(turned, radius):
    angle = np.radians(45 - (turned - FRONT) * STEP)
    return radius * np.array([np.cos(angle), np.sin(angle)]), np.array([-np.sin(angle), np.cos(angle)])


for step in range(32):
    ride = Parts()
    ride.lathe(0, 0, [(40, 3.5), (40, FLOOR)], 16, 11.25 - step * STEP)
    ride.lathe(0, 0, [(39.8, EAVE), (40.2, RIM), (0, 52)], 24, 7.5 - step * STEP)
    ride.lathe(0, 0, [(1.8, 52), (1.8, 65.5)], 6)
    for horse in range(8):
        middle, along = seat(step + 16 * horse, 33)

        out = middle / 33 * .3

        def card(outline):
            ride.hull([(*(middle + along * a + out * side), z) for a, z in outline for side in (-1, 1)], cut=True)

        card([(-5, FLOOR - .1), (5, FLOOR - .1), (7, 27), (-7, 27)])
        post, across = seat(step + 16 * horse - POST_AHEAD, 34.4)
        ride.panel([(*(post + across * a), z) for a, z in ((-.8, FLOOR), (.8, FLOOR), (.8, EAVE), (-.8, EAVE))])
    shape.views([f'o{3 + step}'] * 4, ride)

for picture in range(RIDER_PICTURES):
    for view in range(4):
        (x, y), _ = seat(picture + RIDER_FIRST - 32 * view, 33)
        shape.picture(f'o{35 + picture}', view, Parts().stand(x, y))
