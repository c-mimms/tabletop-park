"""Two brick castles with a banner between their flagpoles and a red and white arch over the path."""
import numpy as np

from gate import Gate, limb
from shapekit import TRUE, Parts

PIER, WALL = (8, 15.5), 14.2
ARCH = 6
SAG = [(-20.5, 92.5, 80.5), (-14, 90.8, 79), (-7, 89.6, 78), (0, 89, 77.4), (7, 89.6, 78), (14, 90.8, 79), (20.5, 92.5, 80.5)]


def castle(parts, y):
    parts.box(-WALL, WALL, y - WALL, y + WALL, 0, 42)
    near, far = PIER
    for a in (-1, 1):
        for b in (-1, 1):
            cx, cy = a * (near + far) / 2, y + b * (near + far) / 2
            parts.box(cx - 3.75, cx + 3.75, cy - 3.75, cy + 3.75, 0, 47)
            parts.lathe(cx, cy, [(5, 46.5), (5.7, 48.5), (5.2, 51.5), (3.4, 55.5), (1.5, 60), (.9, 66.5)], 8)
    for side in (-1, 1):
        for along in (-5, 0, 5):
            for low, high, half in ((42, 44, 2.51), (44, 47.5, 1.4)):
                inner, outer = sorted((side * (WALL - 2.2), side * WALL))
                parts.box(inner, outer, y + along - half, y + along + half, low, high)
                parts.box(along - half, along + half, y + inner, y + outer, low, high)
    parts.lathe(0, y, [(10.6, 42), (10.2, 46), (8.6, 50), (5.4, 53.4), (0, 54.8)], 12)
    parts.lathe(0, y, [(1, 53.5), (1.8, 54.5), (1.8, 57), (.8, 59)], 6)
    parts.ring(0, y, .8, .8, 58, 97, 6)
    parts.lathe(0, y, [(.8, 96.5), (1.6, 97.5), (1.6, 99.5), (.6, 101)], 6)


def arch(parts):
    knees = [(ARCH, -12.5, 46), (ARCH, 0, 55), (ARCH, 12.5, 46)]
    for y in (-17, 17):
        parts.ring(ARCH, y, 2.1, 2.1, 0, 23, 8).ring(ARCH, y, 2.1, 3.8, 23, 27, 8)
        knee = knees[0 if y < 0 else 2]
        tube(parts, (ARCH, y, 26), knee, 3.1, 3.7)
        tube(parts, knee, knees[1], 3.7, 3.7)
        up = [knee[i] + (knees[1][i] - knee[i]) * .12 for i in range(3)]
        down = [knee[i] + ((ARCH, y, 26)[i] - knee[i]) * .12 for i in range(3)]
        tube(parts, down, up, 4.3, 4.3)
    tube(parts, (ARCH, -2.4, 54), (ARCH, 2.4, 54), 4.3, 4.3)


def tube(parts, a, b, r0, r1, sides=8):
    a, b = np.array(a, float) * TRUE, np.array(b, float) * TRUE
    along = (b - a) / np.linalg.norm(b - a)
    up = np.cross(along, (1, 0, 0))
    turns = (np.arange(sides) + .5) * 2 * np.pi / sides
    parts.hull([(p + r * (np.cos(t) * np.array([1, 0, 0]) + np.sin(t) * up)) / TRUE for p, r in ((a, r0), (b, r1)) for t in turns])


def statue(parts, foot, hip, chest, hat, grip, elbow, knee):
    limb(parts, hip, 3.2, chest, 4)
    limb(parts, chest, 3.9, (hat[0], hat[1], hat[2] - 4), 3.4)
    parts.lathe(hat[0], hat[1], [(2.8, hat[2] - 4.6), (3.6, hat[2] - 2.5), (3.6, hat[2] + 2.6), (2.6, hat[2] + 4.2)], 8)
    limb(parts, hip, 3.4, foot, 2.7)
    limb(parts, hip, 2.9, knee, 2.2)
    limb(parts, chest, 2.4, grip, 1.8)
    limb(parts, chest, 2.4, elbow, 2.2)


def banner(parts):
    for (a, top, low), (b, top2, low2) in zip(SAG, SAG[1:]):
        parts.panel([(0, a, low), (0, b, low2), (0, b, top2), (0, a, top)])
    return parts


gate = Parts()
for y in (-32, 32):
    castle(gate, y)
    e = 1 if y < 0 else -1
    gate.panel([(0, y, 97), (0, y + 11.5 * e, 91.5), (0, y + 11.5 * e, 94), (0, y, 99.5)])
    gate.panel([(0, y, 75), (0, y + 11.5 * e, 80), (0, y + 11.5 * e, 82.5), (0, y, 77)])
arch(gate)
banner(gate)
statue(gate, (-.3, -33.5, 63), (0, -37, 71), (0, -39.3, 82), (-.4, -40.6, 91.5), (-.6, -31.6, 80.5), (0, -45, 84), (.5, -46, 73))
statue(gate, (0, 33, 58), (3.2, 38, 68), (3.6, 38.6, 78.5), (4.5, 39.5, 88), (0, 33, 75.5), (8, 42, 74), (7, 42, 59.5))

shape = Gate('rct2.park_entrance.pkent1', gate, [[('x', -16)], [('x', 1.5), ('y', -49)], [('x', -2), ('x', 7)], [('x', 1.5)]])
cloth = banner(Parts())
for view in (0, 3):
    shape.picture('sign', view, cloth, overlay=True)
