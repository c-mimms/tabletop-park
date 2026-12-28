"""Turn wall objects into 3D panels with no hand work. Usage: walls.py ORIGINALS OUT_DIR OBJECT.DAT...

A wall has two flat pictures: image 0 slopes up to the right, image 1 slopes down. Undoing the slope of image 0 maps each pixel to one texel
(along the wall, height). Image 1 is never used, so predicting it tests the method. The end face of the wall shows beside the panel, so the sprite's extra width is the wall's thickness."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import glb
import raster
import rct2
import rides
import shades

LENGTH = 32
CANVAS, ORIGIN = (96, 200), (48, 160)
REGISTER = {0: (-32, 16), 1: (-1, 2)}


def panel(sprite):
    """Undo the slope of image 0. Returns palette indices, row = height (row 8 is the ground), column = distance along the wall, plus the thickness."""
    columns = np.nonzero(sprite.mask.any(0))[0] + sprite.x
    thick = int(np.clip(columns.max() - columns.min() + 1 - LENGTH, 1, 8))
    left = columns.min() + thick if len(columns) >= LENGTH else 2 - LENGTH
    out = np.zeros((168, LENGTH), int)
    for u in range(LENGTH):
        c = left + u - sprite.x
        if 0 <= c < sprite.pixels.shape[1]:
            r = np.nonzero(sprite.mask[:, c])[0]
            z = (LENGTH - u) // 2 - (r + sprite.y) + 8
            keep = (z >= 0) & (z < len(out))
            out[z[keep], u] = sprite.pixels[r[keep], c]
    return out, thick


def trim(index):
    """Drop the top texel of every vertical run: it shows the panel's top face, which the extrusion draws again."""
    solid = index > 0
    above = np.vstack([solid[1:], np.zeros((1, LENGTH), bool)])
    below = np.vstack([np.zeros((1, LENGTH), bool), solid[:-1]])
    return np.where(solid & ~above & below, 0, index)


def rectangles(mask):
    """Cover the True cells with few rectangles (row, column, height, width)."""
    left, found = mask.copy(), []
    for r, c in np.argwhere(mask):
        if not left[r, c]:
            continue
        w = 1
        while c + w < mask.shape[1] and left[r, c + w]:
            w += 1
        h = 1
        while r + h < mask.shape[0] and left[r + h, c:c + w].all():
            h += 1
        left[r:r + h, c:c + w] = False
        found.append((r, c, h, w))
    return found


def solid(mask, thick, lift):
    """Extrude the panel. Returns triangles and texel coordinates; the wall runs along y with its faces at x = 0 and x = thick."""
    P, U = [], []

    def quad(corners, texels):
        for i in ((0, 1, 2), (0, 2, 3)):
            P.append([corners[j] for j in i]); U.append([texels[j] for j in i])

    for r, c, h, w in rectangles(mask):
        a, b, lo, hi = c, c + w, r + lift, r + h + lift
        t = [(c, r), (c + w, r), (c + w, r + h), (c, r + h)]
        quad([(thick, a, lo), (thick, b, lo), (thick, b, hi), (thick, a, hi)], t)
        quad([(0, b, lo), (0, a, lo), (0, a, hi), (0, b, hi)], [t[1], t[0], t[3], t[2]])
    pad = np.pad(mask, 1)
    for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        edge = mask & ~pad[1 + dr:1 + dr + mask.shape[0], 1 + dc:1 + dc + mask.shape[1]]
        line = edge if dr else edge.T
        for r, c, h, w in ((r, c, 1, w) for row in range(line.shape[0]) for r, c, _, w in [(row, s, 1, e - s) for s, e in runs(line[row])]):
            if dr:
                z = r + lift + (dr > 0)
                quad([(0, c, z), (thick, c, z), (thick, c + w, z), (0, c + w, z)], [(c, r + .5), (c, r + .5), (c + w, r + .5), (c + w, r + .5)])
            else:
                y = r + (dc > 0)
                quad([(0, y, c + lift), (thick, y, c + lift), (thick, y, c + w + lift), (0, y, c + w + lift)], [(r + .5, c), (r + .5, c), (r + .5, c + w), (r + .5, c + w)])
    return np.array(P, float), np.array(U, float)


def runs(line):
    d = np.diff(np.concatenate([[0], line.astype(int), [0]]))
    return list(zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]))


class Wall:
    """Built from image 0 only. darker: how many shade steps darker image 1 is."""

    def __init__(self, sprite, darker=0):
        index, self.thick = panel(sprite)
        self.group, self.shade = shades.split(trim(index))
        self.darker = darker
        self.tri, self.uv = solid(self.group > 0, self.thick, -8)

    def picture(self, darker):
        return shades.join(self.group, self.shade - darker)

    def draw(self, side):
        """Render as the game shows it: image 1 in view 0, image 0 in view 3."""
        origin = (ORIGIN[0] + 1 + REGISTER[side][0], ORIGIN[1] + REGISTER[side][1])
        face, bary, _ = raster.render(self.tri - [(self.thick - 1) / 2, 0, 0], raster.camera(0 if side else 270), CANVAS, origin)
        uv = (self.uv[face] * bary[..., None]).sum(-2)
        tex = self.picture(self.darker * side)
        v, u = np.clip(np.floor(uv[..., 1]).astype(int), 0, tex.shape[0] - 1), np.clip(np.floor(uv[..., 0]).astype(int), 0, tex.shape[1] - 1)
        return np.where(face >= 0, tex[v, u], 0)

    def export(self, path, colours):
        glb.write(path, self.tri, self.uv, colours[self.picture(self.darker / 2)][..., :3].astype(np.uint8))


def place(sprite):
    out = np.zeros(CANVAS[::-1], int)
    y, x = np.nonzero(sprite.mask)
    out[y + sprite.y + ORIGIN[1], x + sprite.x + ORIGIN[0]] = sprite.pixels[y, x]
    return out


if __name__ == '__main__':
    originals, out, *paths = sys.argv[1:]
    ride = rides.Rides(originals)
    colours = ride.palette[ride.table(rides.BRIGHT_RED, rides.YELLOW)]
    os.makedirs(out, exist_ok=True)
    loaded = {}
    for path in paths:
        images = rct2.load_object(path)[1]
        if len(images) == 36:
            print(f'{os.path.basename(path)}: door with animation frames, skipped')
            continue
        loaded[os.path.basename(path)[:-4]] = [images.sprite(i) for i in (0, 1)]
    mean = lambda s: shades.split(s.pixels[s.mask])[1].mean()
    darker = np.median([mean(a) - mean(b) for a, b in loaded.values()])
    print(f'image 1 is {darker:.1f} shade steps darker (median of {len(loaded)} walls)')
    rgb = colours[..., :3].astype(float)
    rows = []
    for n, s in loaded.items():
        wall = Wall(s[0], darker)
        wall.export(f'{out}/{n}.glb', colours)
        result = []
        for side in (0, 1):
            guess, real = wall.draw(side), place(s[side])
            both = (guess > 0) & (real > 0)
            result.append((both.sum() / ((guess > 0) | (real > 0)).sum(), np.abs(rgb[guess[both]] - rgb[real[both]]).mean()))
        rows.append((n, *result, len(wall.tri), wall.thick))
    for n, f, h, t, k in sorted(rows, key=lambda r: r[2][0]):
        print(f'{n:9} thick {k} triangles {t:5} | image 0 (used) overlap {f[0]:.1%} colour error {f[1]:.0f} | image 1 (unseen) {h[0]:.1%} {h[1]:.0f}')
    for label, k in (('image 0 (used)', 1), ('image 1 (unseen)', 2)):
        m = np.median([r[k] for r in rows], 0)
        print(f'median {label}: overlap {m[0]:.1%}, colour error {m[1]:.0f} of 255; walls above 90% overlap: {np.mean([r[k][0] > .9 for r in rows]):.0%}')
