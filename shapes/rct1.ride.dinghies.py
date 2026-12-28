import numpy as np

from carkit import Car
from shapekit import Shape

car = Car(Shape('rct1.ride.dinghies'))
shape, body = car.shape, car.body
shape.swing = 14, 10
rim = [(x * a, y * b) for a, b in ((1, 1), (-1, 1), (-1, -1), (1, -1)) for x, y in (((9.6, 1.8), (6.6, 5.2)) if a * b > 0 else ((6.6, 5.2), (9.6, 1.8)))]
body.hull([(x * .9, y * .85, z) for x, y in rim for z in (-1.4, .2)])
for i, a in enumerate(rim):
    b = rim[(i + 1) % len(rim)]
    body.hull([(p[0] * s, p[1] * s, z) for p in (a, b) for s, z in ((.95, -1), (1, .4), (.93, 1.8), (.72, 1.8), (.68, .4))])
car.riders((5.7, .2), (0, 0), .4, 6.4, 11.4, legs=(0, 2.8), broad=2.8)
