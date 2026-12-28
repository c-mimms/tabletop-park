"""Ferris wheel: sixteen level seats between two rims, turning on an axle held by two A-shaped legs."""
import json

import numpy as np

from shapekit import ROOT, Parts, Shape, quarter

shape = Shape('rct2.ride.fwh1')
P = json.load(open(f'{ROOT}/params/ferris_wheel.json'))
Z, COPIES, FRAMES = .8165, 16, 8
RIDERS, TOWARDS_VIEWER = 128, 3
CENTRE, HUB = -16, P['hub']
R, HALF, W = P['rim_r'], P['half'], P['seat_y']


def at(x, y, z):
    return (CENTRE + x, y, HUB + z / Z)


def spot(radius, angle, y):
    return at(radius * np.cos(angle), y, radius * np.sin(angle))


def strip(out, p, q, side, width):
    p, q, d = np.array(p), np.array(q), np.array(side) * width / 2
    out.panel([p - d, q - d, q + d, p + d])


def across(angle):
    return (-np.sin(angle), 0, np.cos(angle) / Z)


def radial(angle):
    return (np.cos(angle), 0, np.sin(angle) / Z)


def wheel(frame):
    out = Parts()
    step = 2 * np.pi / COPIES
    for k in range(COPIES):
        a = step * (k - frame / FRAMES)
        for y in (-HALF, HALF):
            p, q = spot(R, a, y), spot(R, a + step, y)
            strip(out, p, q, radial(a + step / 2), 2.2 * P['rim_w'])
            strip(out, p, q, (0, 1, 0), 2 * P['rim_w'])
            strip(out, spot(P['cap_r'], a, y), spot(R, a, y), across(a), 3 * P['spoke_w'])
        for tie in ('tie1', 'tie2', 'tie3'):
            strip(out, spot(P[tie], a, -HALF), spot(P[tie], a, HALF), across(a), 2.6 * P['tie_w'])
            strip(out, spot(P[tie], a, -HALF), spot(P[tie], a, HALF), radial(a), 2 * P['tie_w'])
        strip(out, spot(R, a, -HALF), spot(R, a, HALF), radial(a), 1.8 * P['rim_w'])
        x, z = R * np.cos(a), R * np.sin(a)
        out.hull([at(x + P[f'{n}_x'], y, z + P[f'{n}_z']) for n in ('back', 'rear', 'foot', 'front') for y in (-W, W)], cut=True)
        for name in ('back', 'bar'):
            dx, dz = P[f'{name}_x'], P[f'{name}_z'] + 1
            strip(out, at(x + dx, -W, z + dz), at(x + dx, W, z + dz), (0, 0, 1), 3)
    out.bar(at(0, -P['axle_y'], 0), at(0, P['axle_y'], 0), 2 * P['axle_r'])
    return out


def legs(side):
    out = Parts()
    top_y, foot_y, floor = side * P['leg_top_y'], side * P['leg_foot_y'], P['foot_height']
    t = np.arange(9) * np.pi / 4
    for a, b in zip(t, t[1:]):
        out.bar(spot(P['ring_r'], a, top_y), spot(P['ring_r'], b, top_y), 1.8 * P['ring_w'], cut=True)
    for end in (-1, 1):
        top, w = at(end * P['leg_top_x'], top_y, P['leg_top_z']), P['leg_w']
        x, v = CENTRE + end * P['leg_foot_x'], P['leg_foot_w']
        out.hull([(top[0] + i * w, top[1] + j * w, top[2]) for i in (-1, 1) for j in (-1, 1)]
                 + [(x + i * v, foot_y + j * v, floor) for i in (-1, 1) for j in (-1, 1)], cut=True)
        out.box(x - P['base_x'], x + P['base_x'], foot_y - P['base_y'], foot_y + P['base_y'], floor - 1.5, floor, cut=True)
    return out


for frame in range(FRAMES):
    shape.views([f'o{3 + view * FRAMES + frame}' for view in range(4)], wheel(frame))

for place in range(RIDERS):
    x = CENTRE - 2 + R * np.cos(-np.pi / 2 - place * 2 * np.pi / RIDERS)
    for view in range(4):
        near = quarter((TOWARDS_VIEWER, TOWARDS_VIEWER, 0), -view & 3)
        shape.picture(f'o{35 + view * RIDERS + place}', view, Parts().stand(x + near[0], near[1]))

low, high = legs(-1), legs(1)
shape.views(['g22150', 'g22152', 'g22151', 'g22153'], low)
shape.views(['g22151', 'g22153', 'g22150', 'g22152'], high)
