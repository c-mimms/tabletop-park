"""Contact sheets: contact_sheet.py ORIGINALS OUT"""
import os, sys
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rides as R

BG = (58, 66, 74, 255)


def grid(rows, labels, scale):
    h, w = rows[0][0].shape[:2]
    sheet = Image.new('RGBA', (w * scale * len(rows[0]), (h * scale + 18) * len(rows)), BG)
    draw = ImageDraw.Draw(sheet)
    for r, row in enumerate(rows):
        for c, cell in enumerate(row):
            image = Image.fromarray(cell).resize((w * scale, h * scale), Image.NEAREST)
            y = r * (h * scale + 18)
            sheet.alpha_composite(image, (c * w * scale, y + 18))
            draw.text((c * w * scale + 6, y + 4), labels[r][c], fill='white')
    return sheet


def main(originals, out):
    rides = R.Rides(originals)
    wheel, support = rides.table(R.YELLOW, R.BORDEAUX_RED), rides.table(R.GREY, R.GREY)
    slide, alt = rides.table(R.BRIGHT_RED, R.YELLOW), rides.table(R.LIGHT_BLUE, R.WHITE)
    wheel_colours = lambda kind: wheel if kind in ('wheel', 'rider') else support
    slide_colours = lambda kind: slide
    cell = lambda draws, pick=slide_colours: R.compose(draws, rides.palette, pick, (200, 230), (100, 176))
    views = range(4)
    rows = [
        [cell(rides.wheel(d, riders=range(0, 128, 8)), wheel_colours) for d in views],
        [cell(rides.wheel(d, surround=False), wheel_colours) for d in views],
        [cell(rides.slide(d, rider=20)) for d in views],
        [cell(rides.slide(d, surround=False)) for d in views],
        [cell(rides.slide(d), lambda kind: alt) for d in views],
    ]
    names = ['Ferris wheel, all riders', 'Ferris wheel, structure only', 'Slide, rider 20',
             'Slide, structure only', 'Slide, recoloured light blue + white']
    grid(rows, [[f'{n}  view {d}' for d in views] for n in names], 2).save(os.path.join(out, 'contact_views.png'))
    steps = [[cell(rides.wheel(d, f, surround=False), wheel_colours) for f in range(8)] for d in views]
    grid(steps, [[f'view {d} step {f}' for f in range(8)] for d in views], 1).save(os.path.join(out, 'contact_wheel_steps.png'))

    paths = []
    for d in views:
        picture = cell(rides.slide(d, surround=False)) // np.array([2, 2, 2, 1], np.uint8)
        for n in range(46):
            sprite, sx, sy, _ = next(x for x in rides.slide(d, n, False) if x[3] == 'rider')
            if sprite.mask.sum() < 4:
                continue
            ys, xs = np.nonzero(sprite.mask)
            x, y = int(100 + sx + sprite.x + xs.mean()), int(176 + sy + sprite.y + ys.mean())
            picture[y - 1:y + 1, x - 1:x + 1] = (255, 60 + n * 4, 255 - n * 5, 255)
        paths.append(picture)
    grid([paths], [[f'Rider path view {d} (blue-pink start, yellow end)' for d in views]], 2).save(os.path.join(out, 'contact_rider_path.png'))


if __name__ == '__main__':
    main(*sys.argv[1:3])
