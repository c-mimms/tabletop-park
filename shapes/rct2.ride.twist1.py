"""Twist: three lattice arms turn about a middle post, and each carries three tubs that turn the other way.

The game's four views of one frame show the arms and tubs at four different angles, and the park draws the shapes of
all four together. So only view 0 gives the structure its faces, each seen from both sides. The riders of every
view are moved onto the tubs of view 0, as cards that turn to the viewer."""
import numpy as np
from shapekit import Parts, Shape, on_screen, quarter

STRUCTURE_FIRST, STRUCTURE_PICTURES = 3, 24
RIDER_FIRST, RIDER_PICTURES = 27, 216
VIEW_STEP = 88
ARM_STEP, TUB_STEP = 3 * 360 / 216, -2 * 360 / 216
ARM_START, TUB_START = 30.1, 285
ARM, REACH = 27, 14


class BothSides(Shape):
    def compile(self):
        super().compile()
        for key, (image, view, sequence, place, faces) in self.faces.items():
            backs = [(kind, source, p[::-1]) for kind, source, p in faces if kind != 'b']
            self.faces[key] = image, view, sequence, place, faces + backs
        for picture in range(RIDER_PICTURES):
            for view in range(4):
                key = f'o{RIDER_FIRST + picture}/{view}'
                if key in self.faces:
                    self.faces[key] = *self.faces[key][:4], rider(picture, view)
        return self


shape = BothSides('rct2.ride.twist1')


def around(degrees):
    angle = np.radians(degrees)
    return np.array([np.cos(angle), np.sin(angle)])


def arm_angle(frame):
    return ARM_START - frame * ARM_STEP


def tub_angle(frame):
    return TUB_START - frame * TUB_STEP


def seat(frame):
    return ARM * around(arm_angle(frame)) + REACH * around(tub_angle(frame))


def rider(picture, view):
    ours = quarter((*seat(picture - VIEW_STEP * view), 0), 0)
    drawn = quarter((*seat(picture), 0), -view & 3)
    return [('b', ('shift', on_screen(drawn, view) - on_screen(ours, view)), np.array([ours]))]


def wall(ride, a, b, z0, z1):
    ride.panel([(*a, z0), (*b, z0), (*b, z1), (*a, z1)])


def block(ride, outline, z0, z1):
    for a, b in zip(outline, outline[1:] + outline[:1]):
        wall(ride, a, b, z0, z1)
    ride.panel([(*p, z1) for p in outline])


def beam(ride, a, b, half_a, half_b, z0, z1):
    along = (b - a) / np.linalg.norm(b - a)
    side = np.array([-along[1], along[0]])
    block(ride, [a - side * half_a, b - side * half_b, b + side * half_b, a + side * half_a], z0, z1)


def post(ride, centre, radius, z0, z1, sides):
    block(ride, [centre + radius * around((i + .5) * 360 / sides) for i in range(sides)], z0, z1)


for picture in range(STRUCTURE_PICTURES):
    ride = Parts(only=0)
    middle = np.zeros(2)
    post(ride, middle, 4, 7, 15, 6)
    post(ride, middle, 3, 15, 38, 6)
    hubs = [ARM * around(arm_angle(picture) - 120 * arm) for arm in range(3)]
    for arm, hub in enumerate(hubs):
        beam(ride, middle, hub * (ARM + 2) / ARM, 8, 2, 26, 28.5)
        beam(ride, hub, hubs[(arm + 1) % 3], .8, .8, 27, 28.5)
        post(ride, hub, 2, 9, 27, 4)
        for tub in range(3):
            degrees = tub_angle(picture + 24 * arm) + 120 * tub
            out = around(degrees)
            centre = hub + REACH * out
            beam(ride, hub, centre, 1.2, 1.2, 4, 6)
            beam(ride, centre - out * 6.5, centre + out * 6, 5.5, 5.5, 4, 12)
    shape.picture(f'o{STRUCTURE_FIRST + picture}', 0, ride)
    for view in range(1, 4):
        shape.picture(f'o{STRUCTURE_FIRST + picture}', view, Parts())

for picture in range(RIDER_PICTURES):
    for view in range(4):
        shape.picture(f'o{RIDER_FIRST + picture}', view, Parts(), overlay=True)
