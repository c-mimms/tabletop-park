"""Fit one cross-section to a coaster style's flat and 25 degree pieces, then sweep it along the game's stored path to make every other piece.
Usage: tracks.py ORIGINALS OPENRCT2_SOURCE STYLE OUT_DIR"""
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy.ndimage import binary_dilation, gaussian_filter1d

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import glb
import raster
import rct2
import rides
import shades
from trackcode import Source

HIGH = .8165
SIDES = 8
FITTED = ('flat', 'up25')
LIT = (*FITTED, 'leftVerticalLoop')
NAMES = ['spine height', 'spine radius', 'rail height', 'rail spacing', 'rail radius', 'tie radius', 'tie elbow out', 'tie elbow height', 'tie gap', 'tie start']
START = np.array([-6, 2.2, -1, 7.5, .7, .8, 9, -5, 10.67, .5])
STEPS = np.array([1, .5, 1, .5, .2, .2, 1, 1, 1, .15])


def degrees(name):
    n = re.search(r'\d+', name)
    return float(n[0]) if n else 0


def unit(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


class Path:
    def __init__(self, rows):
        p = np.array([r[:3] for r in rows], float) * [1, 1, HIGH]
        yaw = np.array([r[3] for r in rows]) * np.pi / 16
        pitch = np.radians([(-1 if r[4].startswith('down') else 1) * (180 if r[4] == 'inverted' else degrees(r[4])) if re.fullmatch(r'flat|inverted|(up|down)\d+', r[4]) else 0 for r in rows])[:, None]
        roll = np.radians([(-1 if r[5].startswith('right') else 1) * degrees(r[5]) for r in rows])[:, None]
        known = np.array(['corkscrew' not in r[4] for r in rows])
        ahead = np.stack([-np.cos(yaw), np.sin(yaw), 0 * yaw], 1)
        side = np.stack([np.sin(yaw), np.cos(yaw), 0 * yaw], 1)
        up = [0, 0, 1] * np.cos(pitch) - ahead * np.sin(pitch)
        up = up * np.cos(roll) - side * np.sin(roll)
        ahead = ahead * np.cos(pitch) + [0, 0, 1] * np.sin(pitch)
        first = unit(p[4] - p[0]) if 'Helix' in rows[0][4] else ahead[0]
        last = unit(p[-1] - p[-5]) if 'Helix' in rows[-1][4] else ahead[-1]
        q = np.concatenate([p[:1] - first * np.arange(12, 0, -1)[:, None], p, p[-1:] + last * np.arange(1, 13)[:, None]])
        q = gaussian_filter1d(q, 3, axis=0, mode='nearest')
        way = unit(np.gradient(q, axis=0))
        up, known = np.pad(up, ((12, 12), (0, 0)), 'edge'), np.pad(known, 12, constant_values=True)
        up = unit(up - (up * way).sum(1)[:, None] * way)
        self.twist(way, up, known)
        up = gaussian_filter1d(up, 5, axis=0, mode='nearest')
        up = unit(up - (up * way).sum(1)[:, None] * way)
        far = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
        cut = slice(11, len(q) - 12)
        self.far, self.q, self.side, self.up = far[cut] - far[cut][0], q[cut], np.cross(way, up)[cut], up[cut]
        self.length = self.far[-1]

    @staticmethod
    def twist(way, up, known):
        """Fill each stretch without stored angles by carrying the direction along and spreading the leftover turn evenly."""
        i = 1
        while i < len(up):
            if known[i]:
                i += 1; continue
            a = i - 1
            b = next(k for k in range(i, len(up)) if known[k])
            wanted = up[b].copy()
            for k in range(a + 1, b + 1):
                v = up[k - 1] - (up[k - 1] @ way[k]) * way[k]
                up[k] = v / np.linalg.norm(v)
            left = np.arctan2(np.cross(up[b], wanted) @ way[b], up[b] @ wanted)
            t = left * np.arange(1, b - a + 1)[:, None] / (b - a)
            up[a + 1:b + 1] = up[a + 1:b + 1] * np.cos(t) + np.cross(way[a + 1:b + 1], up[a + 1:b + 1]) * np.sin(t)
            i = b + 1

    def at(self, s):
        """Position, side and up directions at distances s along the track."""
        return [np.stack([np.interp(s, self.far, v[:, i]) for i in range(3)], -1) for v in (self.q, self.side, self.up)]


def tube(points, a, b, radius):
    """Triangles of a closed tube through points, with cross directions a and b."""
    t = np.arange(SIDES) * 2 * np.pi / SIDES
    rings = points[:, None] + radius * (np.cos(t)[None, :, None] * a[:, None] + np.sin(t)[None, :, None] * b[:, None])
    j = np.arange(SIDES); k = (j + 1) % SIDES
    lo, hi = rings[:-1], rings[1:]
    tri = [np.stack([lo[:, j], lo[:, k], hi[:, k]], 2).reshape(-1, 3, 3), np.stack([lo[:, j], hi[:, k], hi[:, j]], 2).reshape(-1, 3, 3)]
    for ring, c, turn in ((rings[0], points[0], 1), (rings[-1], points[-1], -1)):
        tri.append(np.stack([np.broadcast_to(c, (SIDES, 3)), ring[k][:], ring[j]][::turn], 1))
    return np.concatenate(tri)


def rod(a, b, radius):
    d = (b - a) / np.linalg.norm(b - a)
    u = np.cross(d, [0, 0, 1.]) if abs(d[2]) < .9 else np.cross(d, [1., 0, 0])
    u /= np.linalg.norm(u)
    return tube(np.stack([a, b]), np.stack([u, u]), np.stack([np.cross(d, u)] * 2), radius)


def sweep(path, p):
    """Triangles in game units, with part 0 for the rails and part 1 for the spine and ties."""
    low, thick, high, wide, rail, tie, out, elbow, gap, start = p
    s = np.linspace(0, path.length, max(int(path.length / 2.5), 2) + 1)
    c, side, up = path.at(s)
    tri = [tube(c + up * high + side * w, side, up, rail) for w in (-wide, wide)]
    count = sum(map(len, tri))
    tri.append(tube(c + up * low, side, up, thick))
    n = max(int(round(path.length / gap)), 1)
    for c, side, up in zip(*path.at((np.arange(n) + start) * path.length / n)):
        for w in (-1, 1):
            corner = c + up * elbow + side * w * out
            tri += [rod(c + up * low, corner, tie), rod(corner, c + up * high + side * w * wide, tie)]
    tri = np.concatenate(tri)
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
    return tri / [1, 1, HIGH], n, (np.arange(len(tri)) >= count).astype(int)


class Style:
    def __init__(self, originals, source, style):
        self.g1 = rct2.load_g1(f'{originals}/g1.dat')
        self.source = Source(source, style)
        heights = open(f'{source}/ride/rtd/coaster/{style}.h').read()
        self.lift = int(re.search(r'\.Heights = \{ \d+, \d+, (-?\d+)', heights)[1])

    def path(self, piece):
        """The piece's path, measured from the height of its first tile."""
        height = self.source.tiles(piece)[0][2]
        return Path([(x, y, z + height + self.lift, *turn) for x, y, z, *turn in self.source.paths[piece]])

    def picture(self, piece, d):
        """The game's own picture of a whole piece from one view: the image and the pixel position of the first tile's corner."""
        tiles, layers = self.source.tiles(piece), []
        for i, (x, y, z) in enumerate(tiles):
            for _ in range(d):
                x, y = y, -x
            for n, a, b, c in self.source.images(piece, i, d):
                sprite = self.g1.sprite(n)
                a, b, c = x + a, y + b, z + c
                layers.append((x + y, b - a, (a + b) // 2 - c, sprite))
        layers.sort(key=lambda l: l[0])
        x0, y0 = min(x + s.x for _, x, _, s in layers) - 12, min(y + s.y for _, _, y, s in layers) - 12
        w, h = max(x + s.x + s.mask.shape[1] for _, x, _, s in layers) - x0 + 12, max(y + s.y + s.mask.shape[0] for _, _, y, s in layers) - y0 + 12
        out = np.zeros((h, w), int)
        for _, x, y, s in layers:
            v, u = np.nonzero(s.mask)
            out[v + y + s.y - y0, u + x + s.x - x0] = s.pixels[v, u]
        return out, (-x0, -y0)


def look(mesh, d, size, corner):
    tri = mesh[0] - [16, 16, 0]
    return raster.render(tri, raster.camera(90 * d), size, (corner[0], corner[1] + 16))[0]


def parts(picture):
    """0 empty, 1 rail (secondary colour), 2 spine or tie."""
    return np.where(picture > 0, np.where((picture >= 202) & (picture < 214), 1, 2), 0)


def loss(p, jobs):
    total = 0
    for path, d, want, corner in jobs:
        mesh = sweep(path, p)
        face = look(mesh, d, want.shape[::-1], corner)
        got = np.where(face >= 0, mesh[2][face] + 1, 0)
        total += ((got != want) & ((got > 0) | (want > 0))).sum() / (want > 0).sum()
    return total / len(jobs)


def fit(style):
    jobs = []
    for piece in FITTED:
        path = style.path(piece)
        for d in range(4):
            picture, corner = style.picture(piece, d)
            jobs.append((path, d, parts(picture), corner))
    best, value = START.copy(), loss(START, jobs)
    for scale in (2, 1, .5, .25, .12):
        for _ in range(6):
            before = value
            for i in range(len(START)):
                for s in (1, -1):
                    trial = best.copy(); trial[i] += s * scale * STEPS[i]
                    if min(trial[[1, 4, 5]]) < .3 or trial[8] < 5:
                        continue
                    v = loss(trial, jobs)
                    if v < value:
                        best, value = trial, v
                        break
            if value == before:
                break
    return best, value


def features(n):
    x, y, z = n.T
    return np.stack([np.ones(len(n)), x, y, z, x * y, x * z, y * z, x * x, y * y, *(np.maximum(n @ unit(np.array(v)), 0) ** 8 for v in ((0, 0, 1.), (1., 0, 1), (0, 1., 1), (1., 1, 1)))], 1)


def turned(n, angle):
    c, s = np.cos(np.radians(angle)), np.sin(np.radians(angle))
    return n @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]]).T


def light(style, p):
    """Shade as a function of the surface direction on screen, learned from the fitted pieces and one loop."""
    rows, shade, part = [], [], []
    for piece in LIT:
        mesh = sweep(style.path(piece), p)
        for d in range(4):
            picture, corner = style.picture(piece, d)
            face = look(mesh, d, picture.shape[::-1], corner)
            ok = (face >= 0) & (parts(picture) == np.where(face >= 0, mesh[2][face] + 1, -1))
            rows.append(features(turned(mesh[1][face[ok]], 90 * d))); part.append(mesh[2][face[ok]]); shade.append(shades.split(picture[ok])[1])
    rows, shade, part = map(np.concatenate, (rows, shade, part))
    return [np.linalg.lstsq(np.concatenate([rows[part == k], np.eye(13) * 2]), np.concatenate([shade[part == k], [shade[part == k].mean() * 2] + [0] * 12]), rcond=None)[0] for k in (0, 1)]


def paint(mesh, lamp, angles):
    """Palette index per triangle, averaged over the given view angles."""
    level = np.mean([np.stack([features(turned(mesh[1], a)) @ l for l in lamp])[mesh[2], np.arange(len(mesh[0]))] for a in angles], 0)
    return np.where(mesh[2] == 0, 202, 243) + np.clip(np.round(level), 0, 11).astype(int)


def judge(job):
    piece, p, lamp, colours, out = job
    rows = []
    path = STYLE.path(piece)
    mesh = sweep(path, p)
    for d in range(4):
        real, corner = STYLE.picture(piece, d)
        face = look(mesh, d, real.shape[::-1], corner)
        guess = np.where(face >= 0, paint(mesh, lamp, [90 * d])[face], 0)
        a, b = guess > 0, real > 0
        near = lambda m: binary_dilation(m, np.ones((3, 3)))
        same = a & b
        rgb = colours[..., :3].astype(float)
        rows.append(((a & b).sum() / (a | b).sum(), ((a & near(b)).sum() + (b & near(a)).sum()) / (a.sum() + b.sum()),
                     (parts(guess)[same] == parts(real)[same]).mean() if same.any() else 0, np.abs(rgb[guess[same]] - rgb[real[same]]).mean() if same.any() else 255))
    index = paint(mesh, lamp, np.arange(0, 360, 15))
    atlas = np.arange(256).reshape(16, 16)
    uv = np.repeat(np.stack([index % 16 + .5, index // 16 + .5], -1)[:, None], 3, 1)
    glb.write(f'{out}/{piece}.glb', mesh[0] - [16, 16, 0], uv, colours[atlas][..., :3].astype(np.uint8))
    return piece, 'corkscrew' not in str(STYLE.source.paths[piece]), len(mesh[0]), np.mean(rows, 0)


def start(*args):
    global STYLE
    STYLE = Style(*args)


if __name__ == '__main__':
    originals, source, name, out = sys.argv[1:]
    os.makedirs(out, exist_ok=True)
    start(originals, source, name)
    ride = rides.Rides(originals)
    colours = ride.palette[ride.table(rides.BRIGHT_RED, rides.YELLOW)]
    p, value = fit(STYLE)
    print('fit', round(value, 3), {n: round(float(v), 2) for n, v in zip(NAMES, p)})
    lamp = light(STYLE, p)
    np.savez(f'{out}/fit.npz', p=p, lamp=lamp)
    used = lambda piece: {n for i in range(len(STYLE.source.tiles(piece))) for d in range(4) for n, *_ in STYLE.source.images(piece, i, d)}
    seen = set().union(*map(used, LIT))
    ready = []
    for piece in STYLE.source.functions:
        try:
            if piece in STYLE.source.paths and all(any(STYLE.source.images(piece, i, d) for i in range(len(STYLE.source.tiles(piece)))) for d in range(4)):
                ready.append(piece)
        except (TypeError, IndexError, AttributeError, UnboundLocalError):
            pass
    print(f'{len(STYLE.source.functions)} pieces in the style, {len(ready)} readable')
    with ProcessPoolExecutor(10, initializer=start, initargs=(originals, source, name)) as pool:
        rows = list(pool.map(judge, [(q, p, lamp, colours, out) for q in ready], chunksize=4))
    for piece, plain, n, r in sorted(rows, key=lambda r: -r[3][1]):
        print(f'{piece:42} {"used" if used(piece) & seen else "unseen" if plain else "corkscrew"} triangles {n} overlap {r[0]:.1%} within 1 pixel {r[1]:.1%} right part {r[2]:.1%} colour error {r[3]:.0f}')
