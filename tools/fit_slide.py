"""Fit the slide's parameters to the sprites. Usage: fit_slide.py ORIGINALS OUT.json [HELD_OUT_VIEW]"""
import json
import sys

import numpy as np

import raster
import rides
import slide_model

SIZE, ORIGIN = (90, 150), (45, 135)
EMPTY, RED, YELLOW, GREY = 0, 1, 2, 3
ACCEPTS = {'tower': (RED, YELLOW), 'dome': (RED, YELLOW), 'brim': (RED, YELLOW), 'bracket': (GREY,),
           'chute_outside': (RED,), 'chute_floor': (GREY,), 'chute_inside': (GREY,), 'chute_rim': (GREY, RED),
           'chute_under': (GREY, RED), 'post': (GREY,), 'cage_bar': (GREY,), 'cage_panel': (GREY,), 'cage_floor': (GREY,),
           'sign_face': (GREY, YELLOW), 'sign_top': (YELLOW,), 'sign_side': (YELLOW,), 'sign_back': (YELLOW, GREY), 'pole': (GREY,), 'ball': (GREY,)}
STEPS = {'pitch': .5, 'out_slope': .01, 'start': 4., 'turns': .03, 'cx': .3, 'cy': .3}
SHAPE_ONLY = 1.0
COLOUR = 0.35


def targets(originals):
    ride = rides.Rides(originals)
    index = np.zeros((256, 3), np.uint8)
    index[:, 0] = np.arange(256)
    out = []
    for d in range(4):
        px = rides.compose(ride.slide(d, surround=False), index, lambda kind: np.arange(256, dtype=np.uint8), SIZE, ORIGIN)
        i, solid = px[..., 0].astype(int), px[..., 3] > 0
        label = np.where((i >= 243) & (i < 255), RED, np.where((i >= 202) & (i < 214), YELLOW, GREY))
        out.append(np.where(solid, label, EMPTY))
    return out


def score(params, target, views):
    items, _ = slide_model.build(**params)
    names, tri, _, part, _ = raster.merge(items)
    allowed = np.ones((len(names), 4), bool)
    for k, name in enumerate(names):
        if name.split(':')[0] in ACCEPTS:
            allowed[k] = False
            allowed[k, list(ACCEPTS[name.split(':')[0]])] = True
    total, stats = 0, []
    for d in views:
        face = raster.render(tri, raster.camera(90 * d), SIZE, (ORIGIN[0] + .5, ORIGIN[1]))[0]
        drawn, real = face >= 0, target[d] > 0
        both = drawn & real
        wrong = int((~allowed[part[face[both]], target[d][both]]).sum())
        shape = int((drawn ^ real).sum())
        total += SHAPE_ONLY * shape + COLOUR * wrong
        stats.append((both.sum() / (drawn | real).sum(), shape, wrong))
    return total, stats


def fit(target, views, rounds=12):
    p = dict(slide_model.DEFAULT)
    step = {k: STEPS.get(k, 1.0) for k in p}
    best = score(p, target, views)[0]
    for _ in range(rounds):
        for k in p:
            for sign in (1, -1):
                trial = {**p, k: p[k] + sign * step[k]}
                s = score(trial, target, views)[0]
                if s < best:
                    best, p, step[k] = s, trial, step[k] * 1.3
                    break
            else:
                step[k] *= .6
    return p


if __name__ == '__main__':
    target = targets(sys.argv[1])
    held = [int(sys.argv[3])] if len(sys.argv) > 3 else []
    p = fit(target, [d for d in range(4) if d not in held])
    for d in range(4):
        iou, shape, wrong = score(p, target, [d])[1][0]
        print(f'held {held} view {d}{" HELD OUT" if d in held else ""}: overlap {iou:.3f}, outline pixels wrong {shape}, colour group wrong {wrong}')
    json.dump({k: round(float(v), 4) for k, v in p.items()}, open(sys.argv[2], 'w'), indent=1)
