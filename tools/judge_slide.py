"""Held-out test: predict each sprite from the other three. Usage: judge_slide.py ORIGINALS PARAMS_DIR OUT.png"""
import json
import sys

import numpy as np
from PIL import Image

import rides
from texture_slide import ORIGIN, SIZE, Slide, split


def compare(a, b, ramps):
    both = (a[..., 3] > 0) & (b[..., 3] > 0)
    either = (a[..., 3] > 0) | (b[..., 3] > 0)
    x, y = a[both][:, :3].astype(float), b[both][:, :3].astype(float)
    kind = {tuple(c): g for g, ramp in ramps.items() for c in ramp[:, :3].tolist()}
    same = np.mean([kind.get(tuple(p)) == kind.get(tuple(q)) for p, q in zip(x.astype(int).tolist(), y.astype(int).tolist())])
    return both.sum() / either.sum(), same, np.abs(x - y).mean()


if __name__ == '__main__':
    originals, folder, out = sys.argv[1:4]
    white = lambda im: np.where(im[..., 3:] > 0, im, 255)[..., :3].astype(np.uint8)
    columns = []
    for h in range(4):
        model = Slide(originals, json.load(open(f'{folder}/fit_h{h}.json')), [d for d in range(4) if d != h])
        table = model.ride.table(rides.BRIGHT_RED, rides.YELLOW)
        real = [rides.compose(model.ride.slide(d, surround=False), model.ride.palette, lambda k: table, SIZE, ORIGIN) for d in range(4)]
        guess = model.render(90 * h)
        for label, im in (('model', guess), ('next sprite, unchanged', real[(h + 1) % 4])):
            o, s, e = compare(im, real[h], model.ramps())
            print(f'HELD OUT view {h}, {label}: overlap {o:.1%}, same colour group {s:.1%}, mean colour error {e:.1f} of 255')
        columns.append(np.concatenate([white(real[h]), white(guess)]))
    im = Image.fromarray(np.concatenate(columns, 1))
    im.resize((im.width * 4, im.height * 4), 0).save(out)
