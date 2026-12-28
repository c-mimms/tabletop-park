"""Orbit frames with the wheel turning, and a 15-degree sheet. Usage: turntable_wheel.py ORIGINALS PARAMS.json BLENDER_FRAMES OUT_DIR TURNS"""
import json
import os
import sys
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from texture_wheel import Wheel

WIDE = dict(size=(190, 200), origin=(95, 172))
GROUND = (222, 228, 232)
INK = (30, 40, 50)


def flat(rgba, scale):
    im = Image.fromarray(np.where(rgba[..., 3:] > 0, rgba, (*GROUND, 255))[..., :3].astype(np.uint8))
    return im.resize((im.width * scale, im.height * scale), 0)


def prepare(originals, params, *rest):
    global model, real, font, frames, out, turns, names
    model = Wheel(originals, json.load(open(params)))
    frames, out, turns, names = rest
    font = ImageFont.load_default(26)
    real = [[flat(model.real(d, f), 4) for f in range(8)] for d in range(4)]


def page(k):
    """Save one video frame. Returns the pair of pictures for the sheet at every 15 degrees."""
    angle, step = 360 * k / len(names), int(128 * turns * k / len(names)) % 128
    near = round(angle / 90) % 4
    glb = Image.open(f'{frames}/{names[k]}').convert('RGB')
    drawn = model.render(angle, step, **WIDE)
    im = Image.new('RGB', (2120, 880), GROUND)
    for x, label, panel in ((0, f'Original sprite, view {near + 1}', real[near][step % 8]), (600, 'Model, drawn like the game', flat(drawn, 4)),
                            (1360, 'GLB file for the Quest', glb)):
        im.paste(panel, (x, 50))
        ImageDraw.Draw(im).text((x + 24, 14), label, INK, font)
    ImageDraw.Draw(im).text((2000, 840), f'{angle:.0f} deg', INK, font)
    im.save(f'{out}/video/{k:03d}.png')
    return (angle, flat(drawn, 2), glb.resize((380, 400))) if angle % 15 == 0 else None


if __name__ == '__main__':
    originals, params, frames, out, turns = *sys.argv[1:5], int(sys.argv[5])
    names = sorted(f for f in os.listdir(frames) if f.endswith('.png'))
    os.makedirs(f'{out}/video', exist_ok=True)
    with Pool(6, prepare, (originals, params, frames, out, turns, names)) as pool:
        cells = [c for c in pool.map(page, range(len(names)), 8) if c]
    sheet = Image.new('RGB', (12 * 380, 4 * 430), GROUND)
    for n, (angle, drawn, glb) in enumerate(cells):
        x, y = n % 12 * 380, n // 12 * 860
        sheet.paste(drawn, (x, y + 30))
        sheet.paste(glb, (x, y + 445))
        ImageDraw.Draw(sheet).text((x + 8, y + 4), f'{angle:.0f}' + (' = sprite view' if angle % 90 == 0 else ''), INK, ImageFont.load_default(18))
    sheet.save(f'{out}/turntable.png')
