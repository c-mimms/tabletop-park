"""Space rings: a rider's gyroscope, a fixed hoop on two struts with three rings and a seat turning inside it. The ride has four."""
import numpy as np

from shapekit import Parts, Shape, quarter

Z, ZC = .8165, 16.25
FRAMES, LEAN, TOWARDS_VIEWER = 88, .25, 2
TILT = """
    5,3,14 5,7,28 8,12,45 10,15,62 15,16,75 17,20,93 22,22,105 23,24,120
    25,30,134 30,30,150 35,35,164 37,37,1 38,38,19 38,40,31 45,45,47 47,46,60
    52,51,74 53,52,90 55,55,105 60,59,120 65,61,135 67,66,150 68,68,169 75,74,11
    80,76,30 82,78,45 82,83,60 85,88,75 90,90,90 95,94,105 97,97,120 98,98,134
    100,100,150 105,105,166 107,111,1 112,113,17 113,117,31 118,120,46 120,124,60 127,126,74
    133,127,91 137,131,105 143,132,121 150,135,136 157,139,150 163,142,164 165,143,172 172,150,173
    0,22,150 5,25,135 8,24,119 15,22,103 17,20,90 22,16,75 25,15,61 30,13,49
    37,8,34 38,7,21 45,7,9 52,179,19 53,177,30 60,171,45 65,169,59 67,165,69
"""
ANGLES = [(0, 0, 15 * f % 180) for f in range(24)] + [tuple(map(int, a.split(','))) for a in TILT.split()]


def turned(axis, degrees):
    a = np.radians(degrees)
    k = np.array(axis, float)
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K


def game(true):
    return np.asarray(true) / [1, 1, Z] + [0, 0, ZC]


def ring(out, frame, radius, width, sides):
    t = np.arange(sides + 1) * 2 * np.pi / sides
    spokes = np.stack([0 * t, np.sin(t), np.cos(t)], 1) @ frame.T
    for a, b in zip(spokes, spokes[1:]):
        lean = (a + b) / np.linalg.norm(a + b) + LEAN * frame[:, 0]
        d = lean / np.linalg.norm(lean) * width * .625
        out.panel(game([a * radius - d, b * radius - d, b * radius + d, a * radius + d]))


def gyroscope(phi, psi, chi):
    out = Parts()
    ring(out, np.eye(3), 11.75, 1.8, 12)
    first = turned((0, 1, 0), -phi)
    second = first @ turned((0, 0, 1), psi)
    third = second @ turned((0, 1, 0), -chi)
    ring(out, first, 10.75, 1.8, 10)
    ring(out, second, 9.75, 1.5, 10)
    ring(out, third, 8.5, 1.5, 10)
    t = np.arange(6) * np.pi / 3
    out.panel(game(np.stack([3.3 * np.cos(t), 3.3 * np.sin(t), 0 * t - .8], 1) @ third.T))
    for y in (-2.4, 2.4):
        out.panel(game(np.array([(3, y - .8, -.8), (3, y + .8, -.8), (3, y + .8, 4), (3, y - .8, 4)]) @ third.T), cut=False)
    out.panel(game(np.array([(3, -3, 2.5), (3, 3, 2.5), (3, 3, 4), (3, -3, 4)]) @ third.T), cut=False)

    t = (np.arange(9)) * np.pi / 4
    for a, b in zip(t, t[1:]):
        out.panel([(r * np.cos(w), r * np.sin(w), z) for r, w, z in ((12.4, a, 2), (12.4, b, 2), (10.8, b, 3), (10.8, a, 3))])
    for side in (-1, 1):
        top = np.array((0, 11.75 * side, ZC))
        for foot in ((0, 11.75 * side, 2), (-7, 9.5 * side, 2.5), (7, 9.5 * side, 2.5)):
            for d in (np.array((.7, 0, 0)), np.array((0, .7, 0))):
                out.panel([top - d, top + d, foot + d, foot - d])
    return out


shape = Shape('rct2.ride.srings')
for frame in range(FRAMES):
    shape.views([f'o{3 + view + 4 * frame}' for view in range(4)], gyroscope(*ANGLES[frame]))
    for view in range(4):
        near = quarter((TOWARDS_VIEWER, TOWARDS_VIEWER, 0), -view & 3)
        shape.picture(f'o{3 + 4 * FRAMES + view + 4 * frame}', view, Parts().stand(near[0], near[1]))
