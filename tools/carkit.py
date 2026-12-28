"""Ride cars. The front of a car is at -x. Lengths are map units, heights the game's own."""
import numpy as np

from shapekit import TRUE, Parts, Shape


class Car:
    """One car type of a ride. body holds its solids; riders adds a row of people."""

    def __init__(self, shape, car=0):
        self.shape, self.pictures = shape, shape.data['headings'][car]['pictures']
        self.body, self.rows = Parts(underside=True), 0
        shape.views(self.row(0), self.body)

    def row(self, n):
        return [self.pictures[heading][n] for heading in (0, 8, 16, 24)]

    def wheels(self, xs, inner, outer, z, radius, sides=8):
        angles = (np.arange(sides) + .5) * 2 * np.pi / sides
        for x in xs:
            for ys in ((inner, outer), (-outer, -inner)):
                self.body.hull([(x + radius * np.cos(a), y, z + radius / TRUE[2] * np.sin(a)) for y in ys for a in angles])

    def walls(self, x0, x1, half, z0, z1, thick=.6):
        for y in (-half, half - thick):
            self.body.box(x0, x1, y, y + thick, z0, z1)

    def loft(self, ribs, bevel=.35):
        """A solid through cross-sections (x, half width, bottom, top) with bevelled edges: noses, boilers, fuselages."""
        def rib(x, half, low, high):
            lift = (high - low) * bevel
            return [(x, y * s, z) for s in (-1, 1) for y, z in ((half, low + lift), (half, high - lift), (half * (1 - bevel), low), (half * (1 - bevel), high))]
        for a, b in zip(ribs, ribs[1:]):
            self.body.hull(rib(*a) + rib(*b))

    def trough(self, ribs, thick=.9, floor=.6):
        """An open hull through cross-sections (x, half width at the rim, height of the rim, half width and height of the bottom)."""
        for a, b in zip(ribs, ribs[1:]):
            self.body.hull([(x, y * s, z) for x, _, _, y, low in (a, b) for s in (-1, 1) for z in (low, low + floor)])
            for s in (-1, 1):
                self.body.hull([(x, y * s, z) for x, rim, top, base, low in (a, b)
                                for y, z in ((base, low), (rim, top), (max(rim - thick, 0), top), (max(base - thick, 0), low + floor))])

    def riders(self, x, ys, low, neck, top, legs=None, broad=2.4):
        """One row: a head and a body for each of the people at ys. x is one place for all or one for each."""
        self.rows += 1
        people = Parts(underside=True)
        for x, y in np.broadcast(x, ys):
            middle = (neck + top) / 2 - .4
            people.ring(x, y, 1.7, 2.2, neck, middle, 8)
            people.ring(x, y, 2.2, 1.2, middle, top, 8)
            people.box(x - 1.5, x + 1.5, y - broad, y + broad, low, neck)
            if legs:
                people.box(x - 4.3, x - 1.5, y - 1.6, y + 1.6, *legs)
        self.shape.views(self.row(self.rows), people)
        return people
