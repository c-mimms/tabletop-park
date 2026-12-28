"""Held-out test: predict all 8 steps of one view from the other three views. Usage: judge_wheel.py ORIGINALS PARAMS.json VIEW OUT.png"""
import json
import sys

import numpy as np
from PIL import Image

from judge_slide import compare
from texture_wheel import Wheel

if __name__ == '__main__':
    originals, params, h, out = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
    model = Wheel(originals, json.load(open(params)), [d for d in range(4) if d != h])
    white = lambda im: np.where(im[..., 3:] > 0, im, 255)[..., :3].astype(np.uint8)
    for label, guess in (('model', lambda f: model.render(90 * h, f)), ('opposite sprite, unchanged', lambda f: model.real((h + 2) % 4, f)), ('next sprite, unchanged', lambda f: model.real((h + 1) % 4, f))):
        o, s, e = np.mean([compare(guess(f), model.real(h, f), model.ramps()) for f in range(8)], 0)
        print(f'HELD OUT view {h}, {label}: overlap {o:.1%}, same colour group {s:.1%}, mean colour error {e:.1f} of 255')
    Image.fromarray(np.concatenate([white(model.real(h)), white(model.render(90 * h))])).save(out)
