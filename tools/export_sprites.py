"""Export every ride sprite as a palette PNG plus offsets.json: export_sprites.py ORIGINALS OUT

PNG values are the game's palette indexes, so recolouring still works. Transparent pixels use index 0.
"""
import json, os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rides as R


def main(originals, out):
    rides = R.Rides(originals)
    sets = {'wheel': (rides.fwh, range(3, 547)), 'wheel_supports': (rides.g1, range(22150, 22154)),
            'slide': (rides.g1, range(R.SLIDE, R.SLIDE + 204))}
    offsets = {}
    for name, (images, ids) in sets.items():
        os.makedirs(os.path.join(out, name), exist_ok=True)
        offsets[name] = {}
        for i in ids:
            s = images.sprite(i)
            if (s.pixels[s.mask] == 0).any():
                raise ValueError(f'{name} {i} draws palette index 0')
            path = os.path.join(out, name, f'{i}.png')
            image = Image.fromarray(np.where(s.mask, s.pixels, 0).astype(np.uint8), 'P')
            image.putpalette(rides.palette.tobytes())
            image.save(path, transparency=0)
            back = np.array(Image.open(path))
            if not (np.array_equal(back != 0, s.mask) and np.array_equal(back[s.mask], s.pixels[s.mask])):
                raise ValueError(f'{path} did not round-trip')
            offsets[name][i] = dict(x=s.x, y=s.y, width=s.mask.shape[1], height=s.mask.shape[0])
        print(name, len(ids))
    json.dump(offsets, open(os.path.join(out, 'offsets.json'), 'w'), indent=1)


if __name__ == '__main__':
    main(*sys.argv[1:3])
