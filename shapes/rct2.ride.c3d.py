"""3D cinema: a ball sitting in a square, slightly tapering base."""
import numpy as np

from shapekit import Parts, Shape

MIDDLE, RADIUS, TRUE = 78., 47.6, .8

shape = Shape('rct2.ride.c3d')
cinema = Parts()
cinema.taper((-34.5, 32., -32., 32.), 3., (-32., 30., -30.5, 30.5), 32)
around = np.radians(np.linspace(-72, 90, 9))
cinema.lathe(0, 0, [(max(RADIUS * np.cos(a), .1), MIDDLE + RADIUS / TRUE * np.sin(a)) for a in around], 16)
shape.views(['o3', 'o4', 'o5', 'o6'], cinema)
