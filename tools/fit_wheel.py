"""Fit the wheel's parameters to the sprites. Usage: fit_wheel.py ORIGINALS OUT.json [HELD_OUT_VIEW]"""
import json
import sys

import numpy as np

import raster
import rides
import wheel_model
from wheel_model import is_support

SIZE, ORIGIN = (150, 200), (75, 172)
EMPTY, YELLOW, RED, GREY = 0, 1, 2, 3
GROUP = {'rim': YELLOW, 'rail': YELLOW, 'spoke': RED, 'tie': RED, 'bracket': RED}
STEP = dict(hub=.3, rim_r=.4, half=.3, rim_w=.15, spoke_w=.15, tie_w=.15, seat_y=.3, rail_w=.15, bar_w=.15, leg_w=.2, leg_foot_w=.2, ring_w=.2, leg_top_y=.4)
SUPPORT = ('leg_top_y', 'leg_foot_x', 'leg_foot_y', 'foot_height', 'leg_w', 'leg_foot_w', 'ring_r', 'ring_w',
           'leg_top_x', 'leg_top_z', 'base_x', 'base_y', 'base_h')
SEAT = ('seat_y', 'back_x', 'back_z', 'rear_x', 'rear_z', 'front_x', 'front_z', 'foot_x', 'foot_z', 'rail_w', 'bar_x', 'bar_z', 'bar_w', 'plate')
FINE, REACH = 4, (13, 12)


def group_of(name):
    return next((g for k, g in GROUP.items() if name.startswith(k)), GREY)


def indices(ride, d, frame, kind):
    """Palette index per pixel, 0 where empty. kind: 'wheel', 'support' or 'all'."""
    px = np.zeros((256, 3), np.uint8)
    px[:, 0] = np.arange(256)
    draws = [w for w in ride.wheel(d, frame, (), False) if kind in ('all', w[3])]
    im = rides.compose(draws, px, lambda k: np.arange(256, dtype=np.uint8), SIZE, ORIGIN)
    return np.where(im[..., 3] > 0, im[..., 0].astype(int), 0)


def label(i):
    return np.where(i == 0, EMPTY, np.where((i >= 243) & (i < 255), YELLOW, np.where((i >= 202) & (i < 214), RED, GREY)))


def draw(items, p, d, frame):
    tri, part, copy, src = wheel_model.assemble(items, p, frame)
    face, bary, depth = raster.render(tri, raster.camera(90 * d), SIZE, (ORIGIN[0] + .5, ORIGIN[1]))
    return tri, part, copy, src, face, bary, depth


def score(params, target, shots, support):
    items, p = wheel_model.build(**params)
    items = [i for i in items if is_support(i[0]) == support]
    groups = np.array([group_of(i[0]) for i in items])
    total, stats = 0, []
    for d, f in shots:
        _, part, _, _, face, _, _ = draw(items, p, d, f)
        drawn, real = face >= 0, target[d, f] > 0
        both = drawn & real
        wrong = int((groups[part[face[both]]] != target[d, f][both]).sum())
        shape = int((drawn ^ real).sum())
        total += shape + .5 * wrong
        stats.append((both.sum() / (drawn | real).sum(), wrong / both.sum()))
    return total, np.mean(stats, 0)


def sharp_seat(images, p, d):
    """Overlay the 128 pictures of the seat in one view at 4 times the resolution. Returns the commonest group and its median palette index."""
    gx, gy = (np.arange(-r, r, 1 / FINE) + .5 / FINE for r in REACH)
    gx, gy = np.meshgrid(gx, gy)
    stack = []
    for f in range(8):
        for k in range(16):
            a = wheel_model.turn(k, f)
            c = raster.camera(90 * d) @ [p['rim_r'] * np.cos(a), 0, p['hub'] + p['rim_r'] * np.sin(a) / wheel_model.Z]
            x, y = np.floor(gx + c[0] + ORIGIN[0] + .5).astype(int), np.floor(gy + c[1] + ORIGIN[1]).astype(int)
            stack.append(images[d, f][y, x])
    stack = np.array(stack)
    group = label(stack)
    best = np.stack([(group == g).sum(0) for g in range(4)]).argmax(0)
    return best, np.ma.median(np.ma.array(stack, mask=group != best), 0).filled(0).astype(int)


def draw_seat(items, p, d):
    size = (2 * REACH[0] * FINE, 2 * REACH[1] * FINE)
    tri = np.concatenate([(v * [1, 1, 1 / wheel_model.Z])[f] for _, v, f, _, _ in items])
    part = np.concatenate([np.full(len(f), k) for k, (_, _, f, _, _) in enumerate(items)])
    return part, raster.render(tri, raster.camera(90 * d), size, (REACH[0] * FINE, REACH[1] * FINE), FINE)[0]


def score_seat(params, target, views, _=None):
    items, p = wheel_model.build(**params)
    items = [i for i in items if i[4] == 'seat']
    groups = np.array([group_of(i[0]) for i in items])
    total, good = 0, []
    h, w = target[views[0]].shape
    sx, sy = np.meshgrid((np.arange(w) + .5) / FINE - REACH[0], (np.arange(h) + .5) / FINE - REACH[1])
    for d in views:
        part, face = draw_seat(items, p, d)
        got = np.where(face >= 0, groups[part[np.maximum(face, 0)]], 0)
        clear = np.ones(face.shape, bool)
        for y in (-8, 8):
            c = raster.camera(90 * d) @ [0, y, 0]
            clear &= np.hypot(sx - c[0], sy - c[1]) > 4
        total += ((got != target[d]) & clear).sum() / FINE ** 2
        good.append((got == target[d])[clear & ((got > 0) | (target[d] > 0))].mean())
    return total, good


def fit(p, target, shots, keys, support, rounds, score=score):
    step = {k: STEP.get(k, .4) for k in keys}
    best = score(p, target, shots, support)[0]
    for _ in range(rounds):
        for k in keys:
            for sign in (1, -1):
                trial = {**p, k: p[k] + sign * step[k]}
                s = score(trial, target, shots, support)[0]
                if s < best:
                    best, p, step[k] = s, trial, step[k] * 1.3
                    break
            else:
                step[k] *= .6
    return p


if __name__ == '__main__':
    ride = rides.Rides(sys.argv[1])
    held = [int(sys.argv[3])] if len(sys.argv) > 3 else []
    views = [d for d in range(4) if d not in held]
    wheel = {(d, f): label(indices(ride, d, f, 'wheel')) for d in range(4) for f in range(8)}
    support = {(d, 0): np.where(indices(ride, d, 0, 'support') > 0, GREY, EMPTY) for d in range(4)}
    p = dict(wheel_model.DEFAULT)
    p = fit(p, wheel, [(d, f) for d in views for f in (0, 3)], [k for k in p if k not in SUPPORT + SEAT], False, 6)
    p = fit(p, support, [(d, 0) for d in views], SUPPORT, True, 14)
    seat = {d: sharp_seat({(v, f): indices(ride, v, f, 'wheel') for v in range(4) for f in range(8)}, p, d)[0] for d in range(4)}
    p = fit(p, seat, views, SEAT, None, 16, score_seat)
    print('sharp seat, share of pixels in the right group per view:', np.round(score_seat(p, seat, range(4))[1], 3))
    for d in range(4):
        a, b = score(p, wheel, [(d, f) for f in range(8)], False)[1], score(p, support, [(d, 0)], True)[1]
        print(f'held {held} view {d}{" HELD OUT" if d in held else ""}: wheel overlap {a[0]:.3f}, wrong colour group {a[1]:.3f}; support overlap {b[0]:.3f}')
    json.dump({k: round(float(v), 4) for k, v in p.items()}, open(sys.argv[2], 'w'), indent=1)
