"""Fit a box with a free-form roof to a one-tile shop. Usage: shops.py ORIGINALS OUT_DIR OBJECT.DAT...

The fit moves the four walls, the eaves and a grid of roof heights until the outlines match and until the views that see the same roof point agree on
its colour range. DETAILS holds the parts added by hand: a serving counter, a notch in the footprint and a chimney."""
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy.ndimage import distance_transform_edt, minimum_filter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import glb
import raster
import rct2
import rides
import shades
from texture_slide import view_direction

CANVAS, ORIGIN = (100, 140), (50, 80)
KNOTS = 5
START = [-15, 15, -15, 15, 1, 1, 1, 1] + [26] * KNOTS ** 2
DETAILS = {'PIZZS': {'notch': (11, 1), 'counter': (-13.5, 12.5, 9, 23, 9), 'chimney': (-3.5, 6, 1, 40)}}


def place(sprite):
    out = np.zeros(CANVAS[::-1], int)
    y, x = np.nonzero(sprite.mask)
    y, x, value = y + sprite.y + ORIGIN[1] - 16, x + sprite.x + ORIGIN[0], sprite.pixels[y, x]
    ok = (y >= 0) & (y < CANVAS[1]) & (x >= 0) & (x < CANVAS[0])
    out[y[ok], x[ok]] = value[ok]
    return out


class Mesh:
    def __init__(self):
        self.tri, self.uv, self.part, self.parts = [], [], [], 0

    def quad(self, corners, texels, new=True):
        self.parts += new
        for i in ((0, 1, 2), (0, 2, 3)):
            self.tri.append([corners[j] for j in i]); self.uv.append([texels[j] for j in i]); self.part.append(self.parts - 1)

    def rect(self, a, b, c, d):
        """A new part with one texel per unit. a to b is across, a to d is up."""
        w, h = np.linalg.norm(np.subtract(b, a)), np.linalg.norm(np.subtract(d, a))
        self.quad([a, b, c, d], [(0, 0), (w, 0), (w, h), (0, h)])

    def arrays(self):
        return np.array(self.tri, float), np.array(self.uv, float), np.array(self.part)


def roof_height(heights, u, v):
    a, b = np.clip(u, 0, 1) * (KNOTS - 1), np.clip(v, 0, 1) * (KNOTS - 1)
    i, j = min(int(a), KNOTS - 2), min(int(b), KNOTS - 2)
    a, b = a - i, b - j
    return heights[i, j] * (1 - a) * (1 - b) + heights[i + 1, j] * a * (1 - b) + heights[i, j + 1] * (1 - a) * b + heights[i + 1, j + 1] * a * b


def build(p, detail={}):
    x0, x1, y0, y1 = p[:4]
    X, Y = np.linspace(x0 - p[4], x1 + p[5], KNOTS), np.linspace(y0 - p[6], y1 + p[7], KNOTS)
    H = np.array(p[8:]).reshape(KNOTS, KNOTS)
    top = lambda x, y: roof_height(H, (x - X[0]) / (X[-1] - X[0]), (y - Y[0]) / (Y[-1] - Y[0])) - .5
    m = Mesh()
    m.parts = 1
    for i in range(KNOTS - 1):
        for j in range(KNOTS - 1):
            c = [(X[a], Y[b], H[a, b]) for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
            m.quad(c, [(a - X[0], b - Y[0]) for a, b, _ in c], new=False)
    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    if 'notch' in detail:
        nx, ny = detail['notch']
        corners[2:3] = [(x1, ny), (nx, ny), (nx, y1)]
    for (ax, ay), (bx, by) in zip(corners, corners[1:] + corners[:1]):
        length = np.hypot(bx - ax, by - ay)
        if 'counter' in detail and ax == bx == x0:
            lo, hi, sill, lintel, deep = detail['counter']
            w = lambda y, z: (x0, y, z)
            for a, b, s, t in ((y1, hi, None, None), (hi, lo, 0, sill), (hi, lo, lintel, None), (lo, y0, None, None)):
                s = s or 0
                m.quad([w(a, s), w(b, s), w(b, t or top(x0, b)), w(a, t or top(x0, a))], [(y1 - a, s), (y1 - b, s), (y1 - b, t or top(x0, b)), (y1 - a, t or top(x0, a))], new=a == y1)
            back = x0 + deep
            m.rect((x0, hi, sill), (x0, lo, sill), (back, lo, sill), (back, hi, sill))
            m.rect((back, hi, sill), (back, lo, sill), (back, lo, lintel), (back, hi, lintel))
            m.rect((x0, hi, sill), (back, hi, sill), (back, hi, lintel), (x0, hi, lintel))
            m.rect((back, lo, sill), (x0, lo, sill), (x0, lo, lintel), (back, lo, lintel))
            continue
        m.parts += 1
        n = 4
        for k in range(n):
            s, t = k / n, (k + 1) / n
            a, b = (ax + (bx - ax) * s, ay + (by - ay) * s), (ax + (bx - ax) * t, ay + (by - ay) * t)
            m.quad([(*a, 0), (*b, 0), (*b, top(*b)), (*a, top(*a))], [(s * length, 0), (t * length, 0), (t * length, top(*b)), (s * length, top(*a))], new=False)
    if 'chimney' in detail:
        cx, cy, r, h = detail['chimney']
        q = [(cx - r, cy - r), (cx + r, cy - r), (cx + r, cy + r), (cx - r, cy + r)]
        for a, b in zip(q, q[1:] + q[:1]):
            m.rect((*a, 20), (*b, 20), (*b, h), (*a, h))
        m.rect(*[(*c, h) for c in q])
    return m.arrays()


def loss(p, groups, views):
    tri, _, part = build(p)
    seen = {d: raster.render(tri, raster.camera(90 * d), CANVAS, ORIGIN) for d in views}
    cost = np.mean([((seen[d][0] >= 0) ^ (groups[d] > 0)).sum() / (groups[d] > 0).sum() for d in views])
    clash = []
    for d in views:
        face, bary, _ = seen[d]
        y, x = np.nonzero((face >= 0) & (groups[d] > 0) & (part[face] == 0))
        pos = (tri[face[y, x]] * bary[y, x][..., None]).sum(1)
        for e in views:
            if e != d:
                q = pos @ raster.camera(90 * e).T
                u, v = np.clip(np.floor(q[:, 0] + ORIGIN[0]).astype(int), 0, CANVAS[0] - 1), np.clip(np.floor(q[:, 1] + ORIGIN[1]).astype(int), 0, CANVAS[1] - 1)
                ok = seen[e][2][v, u] < q[:, 2] + 1.5
                clash.append((groups[e][v, u] != groups[d][y, x])[ok].mean() if ok.any() else 1)
    H = np.array(p[8:]).reshape(KNOTS, KNOTS)
    bend = np.abs(np.diff(H, 2, 0)).mean() + np.abs(np.diff(H, 2, 1)).mean()
    return cost + .15 * np.mean(clash) + .002 * bend


def fit(pictures, views=(0, 1, 2, 3)):
    groups = {d: shades.split(pictures[d])[0] for d in views}
    moves = list(np.eye(len(START)))
    for i in range(KNOTS):
        for g in (np.s_[i, :], np.s_[:, i]):
            H = np.zeros((KNOTS, KNOTS)); H[g] = 1
            moves.append(np.concatenate([np.zeros(8), H.ravel()]))
    ramp = np.linspace(-1, 1, KNOTS)
    for H in (np.ones((KNOTS, KNOTS)), np.repeat(ramp[:, None], KNOTS, 1), np.repeat(ramp[None], KNOTS, 0), np.add.outer(-np.abs(ramp), np.zeros(KNOTS)), np.add.outer(np.zeros(KNOTS), -np.abs(ramp))):
        moves.append(np.concatenate([np.zeros(8), H.ravel()]))
    best = np.array(START, float)
    value = loss(best, groups, views)
    for step in (6, 3, 1.5, .75, .4):
        for _ in range(4):
            before = value
            for m in moves[::-1]:
                for s in (step, -step):
                    trial = best + m * s
                    trial[4:8] = np.clip(trial[4:8], 0, 6)
                    if min(trial[1] - trial[0], trial[3] - trial[2]) < 4:
                        continue
                    trial[8:] = np.clip(trial[8:], 1, 70)
                    v = loss(trial, groups, views)
                    if v < value:
                        best, value = trial, v
                        break
            if before - value < .002:
                break
    return best


class Shop:
    def __init__(self, p, pictures, detail={}, views=(0, 1, 2, 3)):
        self.tri, self.uv, self.part = build(p, detail)
        T = self.tri * [1, 1, .8165]
        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        self.normal = n / np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
        self.bake({d: pictures[d] for d in views})

    def bake(self, pictures):
        """One view paints each part, so walls keep the original light and dark pixels. Other views only fill what that view cannot see."""
        seen = {d: raster.render(self.tri, raster.camera(90 * d), CANVAS, ORIGIN) for d in pictures}
        self.tex = []
        for k in range(self.part.max() + 1):
            faces = np.nonzero(self.part == k)[0]
            uv = self.uv[faces]
            w, h = np.maximum(np.ceil(uv.reshape(-1, 2).max(0) - 1e-6), 1).astype(int)
            f, bary, _ = raster.render(np.concatenate([uv, np.zeros((*uv.shape[:2], 1))], -1), np.eye(3), (w, h), (0, 0))
            pos = (self.tri[faces][f] * bary[..., None]).sum(-2)
            normal = np.abs(self.normal[faces]).mean(0) * np.sign(self.normal[faces].mean(0))
            options = []
            for d, picture in pictures.items():
                q = pos @ raster.camera(90 * d).T
                x, y = np.clip(np.floor(q[..., 0] + ORIGIN[0]).astype(int), 0, CANVAS[0] - 1), np.clip(np.floor(q[..., 1] + ORIGIN[1]).astype(int), 0, CANVAS[1] - 1)
                face = seen[d][0][y, x]
                calm = minimum_filter(np.where(seen[d][0] >= 0, self.part[seen[d][0]], -1) == k, 3) & minimum_filter(picture > 0, 3)
                ok = (f >= 0) & (seen[d][2][y, x] < q[..., 2] + 1.2) & (np.where(face >= 0, self.part[face], -1) == k) & (picture[y, x] > 0)
                view = normal @ np.linalg.inv(raster.camera(90 * d))[:, :2]
                right = view[0] > 0
                wanted = right == (abs(normal[1]) > abs(normal[0]))
                options.append((ok.sum() * (1.6 if wanted and abs(normal[2]) < .3 else 1), d, ok, ok & (calm[y, x] | (normal[2] < .3)), np.where(ok, picture[y, x], 0)))
            tex = np.zeros((h, w), int)
            options.sort(key=lambda o: -o[0])
            for inner in (True, False):
                for _, _, ok, clean, value in options:
                    tex = np.where((tex == 0) & (clean if inner else ok & (tex.max() == 0)), value, tex)
            if (tex > 0).any():
                i = distance_transform_edt(tex == 0, return_distances=False, return_indices=True)
                tex = tex[i[0], i[1]]
            else:
                tex[:] = 12
            self.tex.append(tex)
        width = max(t.shape[1] for t in self.tex) + 2
        rows, y = [], 0
        for k, t in enumerate(self.tex):
            rows.append(np.pad(np.pad(t, 1, 'edge'), ((0, 0), (0, width - t.shape[1] - 2)), 'edge'))
            self.uv[self.part == k] += [1, y + 1]
            y += t.shape[0] + 2
        self.atlas = np.concatenate(rows)

    def draw(self, angle, size=CANVAS, origin=ORIGIN, scale=1):
        face, bary, _ = raster.render(self.tri, raster.camera(angle), size, origin, scale)
        uv = (self.uv[face] * bary[..., None]).sum(-2).astype(int)
        return np.where(face >= 0, self.atlas[np.clip(uv[..., 1], 0, self.atlas.shape[0] - 1), np.clip(uv[..., 0], 0, self.atlas.shape[1] - 1)], 0)

    def export(self, path, colours):
        glb.write(path, self.tri, self.uv, colours[self.atlas][..., :3].astype(np.uint8))


def score(guess, real, rgb):
    both = (guess > 0) & (real > 0)
    return both.sum() / ((guess > 0) | (real > 0)).sum(), np.abs(rgb[guess[both]] - rgb[real[both]]).mean()


def convert(job):
    path, out, colours, held_out = job
    name, images = os.path.basename(path)[:-4], rct2.load_object(path)[1]
    real = [place(images.sprite(3 + d)) for d in range(4)]
    rgb, detail = colours[..., :3].astype(float), DETAILS.get(name, {})
    p = fit(real)
    shop = Shop(p, real, detail)
    shop.export(f'{out}/{name}.glb', colours)
    np.save(f'{out}/{name}.npy', p)
    used = np.mean([score(shop.draw(90 * d), real[d], rgb) for d in range(4)], 0)
    unseen = None
    if held_out is not None:
        views = [d for d in range(4) if d != held_out]
        unseen = score(Shop(fit(real, views), real, detail, views).draw(90 * held_out), real[held_out], rgb)
    return name, used, unseen, len(shop.tri), p


if __name__ == '__main__':
    originals, out, *paths = sys.argv[1:]
    ride = rides.Rides(originals)
    colours = ride.palette[ride.table(rides.BRIGHT_RED, None)]
    os.makedirs(out, exist_ok=True)
    jobs = [(p, out, colours, None if len(paths) == 1 and h is None else h) for p in paths for h in ((0, 1, 2, 3) if len(paths) == 1 else (0,))]
    with ProcessPoolExecutor(10) as pool:
        rows = list(pool.map(convert, jobs))
    for name, used, unseen, n, p in sorted(rows, key=lambda r: r[1][0]):
        print(f'{name:9} triangles {n} | used overlap {used[0]:.1%} colour error {used[1]:.0f} | unseen {unseen[0]:.1%} {unseen[1]:.0f}')
    if len(paths) == 1:
        print(np.round(p[:8], 1), np.round(p[8:].reshape(KNOTS, KNOTS), 1), sep='\n')
