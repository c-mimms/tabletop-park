"""Wooden station huts: plank walls and a ridged roof, with a small ridged tower on the entrance."""
from huts import huts
from covers import covers
from shapekit import Parts


def hut():
    return Parts().box(-14.5, 14.5, -13.5, 13.5, 0, 28.7, cut=True).gable(-15.5, 15.5, -14, 14, 28.7, 36.3)


entrance = hut().tower([(8.5, 30), (8.5, 40.5)]).tower([(9.5, 40.5), (9.5, 48)]).tower([(8, 48), (8, 53)], cut=True)
entrance.gable(-10.4, 10.4, -10.6, 10.6, 52.5, 58.7)
shape = huts('rct2.station.wooden', entrance, hut(), Parts().box(-9.7, 9.7, -9.7, 9.7, 40, 48.5), door=(14.5, 13.5, 7, 28),
             windows=(13, 12, 8, 27))
covers(shape, (16, 30), (0, 36.5))
