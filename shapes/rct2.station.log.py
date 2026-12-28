"""Log station huts: log walls and an overhanging ridged roof, with a round drum on the entrance."""
import numpy as np
from huts import huts
from covers import covers
from shapekit import Parts

RADIUS = 14


def hut():
    return Parts().box(-15, 15, -13, 13, 0, 29, cut=True).gable(-16.5, 16.5, -15, 15, 28.5, 37.5)


def drum():
    """The top leans a hair toward view 0, so that the wheel on it comes from that picture and is lit as there."""
    a = np.radians((np.arange(16) + .5) * 22.5)
    round_ = [(RADIUS * np.cos(t), RADIUS * np.sin(t)) for t in a]
    return [(x, y, 33) for x, y in round_] + [(x, y, 50.5 + .02 * x + .021 * y) for x, y in round_]


def board():
    parts = Parts().ring(0, 0, RADIUS + .2, RADIUS + .2, 40.5, 50, sides=16)
    parts.parts[0].facets = [f for f in parts.parts[0].facets if abs(f[0][2]) < .5]
    return parts


entrance = hut().hull(drum(), cut=True)
shape = huts('rct2.station.log', entrance, hut(), board(), door=(15, 13, 6, 27),
             windows=(13, 11.5, 8, 27))
covers(shape, (16, 30), (0, 37), rise=9)
