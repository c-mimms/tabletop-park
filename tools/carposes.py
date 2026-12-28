"""Contact sheet of finished cars between the drawn views: for each car the game's picture, then the solid shape.
  python3 tools/carposes.py OUT.png NAME[:CAR[:RIDERS]]... [-- HEADING...]"""
import os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageChops, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out, *words = sys.argv[1:]
headings = ['2', '6', '14', '26']
if '--' in words:
    cut = words.index('--')
    words, headings = words[:cut], words[cut + 1:]


def draw(word):
    name, car, riders = (word.split(':') + ['0', '2'])[:3] if word.count(':') != 1 else word.split(':') + ['2']
    path = f'{ROOT}/out/tmp/carposes-{name}-{car}.ppm'
    subprocess.run([f'{ROOT}/out/build-mac/poses', f'{ROOT}/out/home', name, car, riders, '4', path, *headings, '--', '0'],
                   check=True, capture_output=True)
    image = Image.open(path).convert('RGB')
    os.remove(path)
    wide = image.width // (2 * len(headings))
    cells = [image.crop((i * wide, 0, (i + 1) * wide, image.height)) for i in range(2 * len(headings))]
    boxes = [ImageChops.difference(c, Image.new('RGB', c.size, c.getpixel((0, c.height - 1)))).getbbox() for c in cells]
    boxes = [b for b in boxes if b]
    box = min(b[0] for b in boxes) - 6, min(b[1] for b in boxes) - 6, max(b[2] for b in boxes) + 6, max(b[3] for b in boxes) + 6
    strip = Image.new('RGB', ((box[2] - box[0]) * len(cells), box[3] - box[1]))
    for i, c in enumerate(cells):
        strip.paste(c.crop(box), (i * (box[2] - box[0]), 0))
    ImageDraw.Draw(strip).text((3, 1), f'{name}:{car}', fill=(255, 255, 0))
    return strip


strips = list(ThreadPoolExecutor(8).map(draw, words))
columns = 2 if len(strips) > 4 else 1
width = max(s.width for s in strips)
rows = [strips[i:i + columns] for i in range(0, len(strips), columns)]
sheet = Image.new('RGB', (width * columns, sum(max(s.height for s in r) for r in rows)))
y = 0
for r in rows:
    for i, s in enumerate(r):
        sheet.paste(s, (i * width, y))
    y += max(s.height for s in r)
sheet.save(out)
print(sheet.size)
