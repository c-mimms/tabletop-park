"""Orbit frames and a 15-degree sheet. Usage: turntable_slide.py ORIGINALS PARAMS.json BLENDER_FRAMES OUT_DIR"""
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import rides
from texture_slide import ORIGIN, SIZE, Slide

originals, params, frames, out = sys.argv[1:5]
model = Slide(originals, json.load(open(params)))
table = model.ride.table(rides.BRIGHT_RED, rides.YELLOW)
font = ImageFont.load_default(26)
GROUND = (222, 228, 232)


def flat(rgba, scale):
    im = Image.fromarray(np.where(rgba[..., 3:] > 0, rgba, (*GROUND, 255))[..., :3].astype(np.uint8))
    return im.resize((im.width * scale, im.height * scale), 0)


real = [rides.compose(model.ride.slide(d, surround=False), model.ride.palette, lambda k: table, SIZE, ORIGIN) for d in range(4)]
names = sorted(f for f in os.listdir(frames) if f.endswith('.png'))
os.makedirs(f'{out}/video', exist_ok=True)
for k, name in enumerate(names):
    angle = 360 * k / len(names)
    page = Image.new('RGB', (1620, 960), GROUND)
    near = round(angle / 90) % 4
    for x, label, im in ((0, f'Original sprite, view {near + 1}', flat(real[near], 6)),
                         (540, 'Model, drawn like the game', flat(model.render(angle), 6)),
                         (1080, 'GLB file for the Quest', Image.open(f'{frames}/{name}').convert('RGB'))):
        page.paste(im, (x, 60))
        ImageDraw.Draw(page).text((x + 24, 18), label, (30, 40, 50), font)
    ImageDraw.Draw(page).text((1480, 915), f'{angle:.0f} deg', (30, 40, 50), font)
    page.save(f'{out}/video/{k:03d}.png')

sheet = Image.new('RGB', (12 * 180, 4 * 330), GROUND)
for k in range(24):
    angle, x, y = 15 * k, k % 12 * 180, k // 12 * 660
    sheet.paste(flat(model.render(angle), 2), (x, y + 30))
    sheet.paste(Image.open(f'{frames}/{names[k * len(names) // 24]}').convert('RGB').resize((180, 300)), (x, y + 360))
    ImageDraw.Draw(sheet).text((x + 8, y + 2), f'{angle}' + (' = sprite view' if angle % 90 == 0 else ''), (30, 40, 50), ImageFont.load_default(18))
sheet.save(f'{out}/turntable.png')
