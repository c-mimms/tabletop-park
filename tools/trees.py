"""Turn tall small scenery into 3D models with no hand work. Usage: trees.py ORIGINALS OUT_DIR OBJECT.DAT...

The model is a stack of rings from the ground to the top, so crown and trunk are one surface. The four outlines give each ring its radius in four
directions, then the ring shrinks until its drawn ellipse stays inside every outline. The sprites' own pixels are projected on, with their light taken out."""
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter, gaussian_filter1d

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import glb
import raster
import rct2
import rides
import shades
from texture_slide import features, view_direction, view_normals

SIDES, COLUMNS = 32, 192
ROUGHNESS = 1.3
CANVAS, ORIGIN = (160, 240), (80, 200)


def place(sprite):
    out = np.zeros(CANVAS[::-1], int)
    y, x = np.nonzero(sprite.mask)
    y, x, value = y + sprite.y + ORIGIN[1], x + sprite.x + ORIGIN[0], sprite.pixels[y, x]
    ok = (y >= 0) & (y < CANVAS[1]) & (x >= 0) & (x < CANVAS[0])
    out[y[ok], x[ok]] = value[ok]
    return out


class Tree:
    def __init__(self, pictures, views=(0, 1, 2, 3)):
        self.views = {d: pictures[d] for d in views}
        self.shape()
        self.bake()

    def shape(self):
        """Radius per ring (one per unit of height) and side."""
        masks = {d: p > 0 for d, p in self.views.items()}
        top = max(ORIGIN[1] - np.nonzero(m.any(1))[0].min() for m in masks.values())
        reach = np.zeros((top, 4))
        count = np.zeros(4)
        for d, m in masks.items():
            for z in range(top):
                x = np.nonzero(m[ORIGIN[1] - z])[0]
                if len(x):
                    left, right = ORIGIN[0] - x.min(), x.max() + 1 - ORIGIN[0]
                    reach[z, (d + 3) % 4] += max(right, .5) / 2 ** .5
                    reach[z, (d + 1) % 4] += max(left, .5) / 2 ** .5
            count[[(d + 3) % 4, (d + 1) % 4]] += 1
        reach /= count
        angle = np.arange(SIDES) * 2 * np.pi / SIDES
        at = lambda k: angle - (np.pi / 4 + k * np.pi / 2)
        weight = np.stack([.25 + .5 * np.cos(at(k)) + .25 * np.cos(2 * at(k)) for k in range(4)])
        radius = np.maximum(reach @ weight, .3)
        direction = np.stack([np.cos(angle), np.sin(angle)], -1)
        for z in range(top):
            for scale in np.linspace(1, .04, 49):
                p = np.concatenate([direction * (radius[z] * scale)[:, None], np.full((SIDES, 1), z)], 1)
                inside = [m[np.clip(np.floor(q[:, 1] + ORIGIN[1]).astype(int), 0, CANVAS[1] - 1), np.clip(np.floor(q[:, 0] * .96 + ORIGIN[0]).astype(int), 0, CANVAS[0] - 1)].mean()
                          for d, m in masks.items() for q in [p @ raster.camera(90 * d).T]]
                if np.mean(inside) > .93:
                    break
            radius[z] *= scale
        radius = gaussian_filter1d(radius, 1, axis=0, mode='nearest')
        rough = gaussian_filter1d((reach - gaussian_filter1d(reach, 4, axis=0, mode='nearest')).std(1), 6, mode='nearest')
        noise = gaussian_filter(np.random.default_rng(1).normal(size=radius.shape), (2, 1), mode=('nearest', 'wrap'))
        radius = np.maximum(radius + noise / noise.std() * np.minimum(rough, .12 * radius.mean(1))[:, None] * ROUGHNESS, .3)
        ring = np.concatenate([direction * radius[..., None], np.repeat(np.arange(top)[:, None, None], SIDES, 1)], -1)
        cap = lambda k: np.repeat(ring[k].mean(0)[None], SIDES, 0)
        ring = np.concatenate([[cap(0)], ring, [cap(-1)]])
        step = np.linalg.norm(np.diff(ring, axis=0), axis=-1).mean(1)
        along = np.concatenate([[0], np.cumsum(np.maximum(step, .05))])
        self.rows = int(np.ceil(along[-1]))
        i, j = np.meshgrid(np.arange(len(ring) - 1), np.arange(SIDES), indexing='ij')
        i, j, k = i.ravel(), j.ravel(), (j.ravel() + 1) % SIDES
        w = COLUMNS / SIDES
        a, b, c, d = ring[i, j], ring[i, k], ring[i + 1, k], ring[i + 1, j]
        uv = lambda jj, ii: np.stack([jj * w, along[ii]], -1)
        self.tri = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
        self.uv = np.concatenate([np.stack([uv(j, i), uv(j + 1, i), uv(j + 1, i + 1)], 1), np.stack([uv(j, i), uv(j + 1, i + 1), uv(j, i + 1)], 1)])
        T = self.tri * [1, 1, .8165]
        flat = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
        area = np.linalg.norm(flat, axis=1)
        self.normal = flat / np.maximum(area, 1e-9)[:, None]
        keep = area > 1e-6
        self.tri, self.uv, self.normal = self.tri[keep], self.uv[keep], self.normal[keep]

    def bake(self):
        A, b = [], []
        seen = {}
        for d, picture in self.views.items():
            face, _, depth = raster.render(self.tri, raster.camera(90 * d), CANVAS, ORIGIN)
            group, shade = shades.split(picture)
            seen[d] = depth, group, shade
            m = (face >= 0) & (group > 0)
            A.append(features(view_normals(self.normal[face[m]], 90 * d))); b.append(shade[m])
        A, b = np.concatenate(A), np.concatenate(b)
        self.light = np.linalg.lstsq(np.vstack([A, np.eye(9) * 4]), np.concatenate([b, [b.mean() * 4] + [0] * 8]), rcond=None)[0]
        flat = np.concatenate([self.uv, np.zeros((*self.uv.shape[:2], 1))], -1)
        f, bary, _ = raster.render(flat, np.eye(3), (COLUMNS, self.rows), (0, 0))
        pos, n = (self.tri[f] * bary[..., None]).sum(-2), self.normal[f]
        self.group, self.offset, best = np.zeros(f.shape, int), np.zeros(f.shape), np.full(f.shape, .02)
        for d, (depth, group, shade) in seen.items():
            q = pos @ raster.camera(90 * d).T
            x, y = np.floor(q[..., 0] + ORIGIN[0]).astype(int), np.clip(np.floor(q[..., 1] + ORIGIN[1]).astype(int), 0, CANVAS[1] - 1)
            facing = np.where((group[y, x] > 0) & (depth[y, x] < q[..., 2] + 3) & (f >= 0), n @ view_direction(90 * d), 0)
            take = facing > best
            lit = features(view_normals(n, 90 * d)) @ self.light
            self.group[take], self.offset[take], best[take] = group[y, x][take], (shade[y, x] - lit)[take], facing[take]
        known = self.group > 0
        self.direct = known.mean()
        i = distance_transform_edt(~np.tile(known, (1, 3)), return_distances=False, return_indices=True)[:, :, COLUMNS:2 * COLUMNS]
        self.group, self.offset = self.group[i[0], i[1] % COLUMNS], self.offset[i[0], i[1] % COLUMNS]

    def draw(self, angle, size=CANVAS, origin=ORIGIN, scale=1):
        """Palette indices with the sprites' own screen-fixed light."""
        face, bary, _ = raster.render(self.tri, raster.camera(angle), size, origin, scale)
        uv = (self.uv[face] * bary[..., None]).sum(-2)
        v, u = np.clip(uv[..., 1].astype(int), 0, self.rows - 1), np.clip(uv[..., 0].astype(int), 0, COLUMNS - 1)
        lit = features(view_normals(self.normal[face], angle)) @ self.light
        return np.where(face >= 0, shades.join(self.group[v, u], self.offset[v, u] + lit), 0)

    def export(self, path, colours):
        flat = np.concatenate([self.uv, np.zeros((*self.uv.shape[:2], 1))], -1)
        f = raster.render(flat, np.eye(3), (COLUMNS, self.rows), (0, 0))[0]
        lit = np.mean([features(view_normals(self.normal, a)) @ self.light for a in range(0, 360, 15)], 0)[f]
        glb.write(path, self.tri, self.uv, colours[shades.join(self.group, self.offset + lit)][..., :3].astype(np.uint8))


def score(guess, real, rgb):
    both = (guess > 0) & (real > 0)
    return both.sum() / ((guess > 0) | (real > 0)).sum(), np.abs(rgb[guess[both]] - rgb[real[both]]).mean()


def convert(job):
    path, out, colours = job
    name, images = os.path.basename(path)[:-4], rct2.load_object(path)[1]
    if len(images) != 4:
        return name, len(images)
    rgb = colours[..., :3].astype(float)
    real = [place(images.sprite(d)) for d in range(4)]
    tree = Tree(real)
    tree.export(f'{out}/{name}.glb', colours)
    used = np.mean([score(tree.draw(90 * d), real[d], rgb) for d in range(4)], 0)
    unseen = np.mean([score(Tree(real, [k for k in range(4) if k != d]).draw(90 * d), real[d], rgb) for d in range(4)], 0)
    return name, used, unseen, len(tree.tri), tree.direct


if __name__ == '__main__':
    originals, out, *paths = sys.argv[1:]
    ride = rides.Rides(originals)
    colours = ride.palette[ride.table(rides.BRIGHT_RED, rides.YELLOW)]
    os.makedirs(out, exist_ok=True)
    with ProcessPoolExecutor(8) as pool:
        rows = list(pool.map(convert, [(p, out, colours) for p in paths]))
    for name, count in (r for r in rows if len(r) == 2):
        print(f'{name}: {count} images, animated, skipped')
    rows = sorted((r for r in rows if len(r) > 2), key=lambda r: r[2][0])
    for n, a, b, t, k in rows:
        print(f'{n:9} triangles {t} | used overlap {a[0]:.1%} colour error {a[1]:.0f} | unseen {b[0]:.1%} {b[1]:.0f} | {k:.0%} of texels from a sprite')
    print(f'{len(rows)} converted; unseen overlap above 80%: {sum(r[2][0] > .8 for r in rows)}')
