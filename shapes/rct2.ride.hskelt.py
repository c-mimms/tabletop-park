"""The spiral slide, with the dimensions of params/spiral_slide.json and the build of tools/slide_model.py.

The surfaces are kept whole and only split where something hides part of them: cutting them as solids
against each other, as shapekit.assign does, gives some 1400 faces a picture."""
import json

import numpy as np

import raster
import shapekit
import slide_model
from shapekit import ROOT, Parts, Shape, on_screen, quarter

SIDES, CHUTE, RIM = 20, 52, .7
ZOOM, CANVAS = 4, (200, 240)
ORIGIN = np.array([100, 185])
FLAT = {'post': 19, 'bar': 16, 'rim': 17, 'under': 246, 'pole': 18, 'ball': 19, 'floor': 12, 'inside': 11, 'panel': 10, 'cagefloor': 11}
VIEWS = (('o3', 'o4', 'o5'), ('o6', 'o7', 'o8'), ('o9', 'o10', 'o11'), ('o12', 'o13', 'o14'))

p = {**slide_model.DEFAULT, **json.load(open(f'{ROOT}/params/spiral_slide.json'))}
MIDDLE = np.array([16, 16])
cx, cy = MIDDLE + (p['cx'], p['cy'])
W, cabin_r, eave, neck = p['wall'], p['cabin_r'], p['eave'], p['neck']


def radius(z):
    return float(slide_model.tower_radius(p, z))


def chute(s):
    """Angle, floor height, inner and outer radius. s runs from 0 at the top to 1 at the bottom."""
    a, z = slide_model.helix(p, s)
    return a, z, radius(np.clip(z, p['base'], neck)) - .6, p['out_r'] - p['out_slope'] * z


def at(a, r, z):
    return np.array([cx + r * np.cos(a), cy + r * np.sin(a), z])


class Surfaces(list):
    """(group, corners, normal), wound anticlockwise round the normal."""

    def face(self, group, corners, toward):
        c = np.array(corners, float)
        normal = sum(np.cross(c[i] - c[0], c[i + 1] - c[0]) for i in range(1, len(c) - 1))
        length = np.linalg.norm(normal)
        if length < 1e-6:
            return
        if normal @ toward < 0:
            c, normal = c[::-1], -normal
        self.append((group, c, normal / length))

    def lathe(self, group, profile, sides, turn):
        for (r0, z0), (r1, z1) in zip(profile, profile[1:]):
            for k in range(sides):
                a, b = turn + 2 * np.pi * k / sides, turn + 2 * np.pi * (k + 1) / sides
                m = (a + b) / 2
                slope = (r0 - r1, z1 - z0)
                toward = np.array([np.cos(m) * slope[1], np.sin(m) * slope[1], slope[0]])
                self.face(group, [at(a, r0, z0), at(b, r0, z0), at(b, r1, z1), at(a, r1, z1)], toward)

    def box(self, group, x0, x1, y0, y1, z0, z1):
        lo, hi = (x0, y0, z0), (x1, y1, z1)
        for axis in range(3):
            i, j = (k for k in range(3) if k != axis)
            for end, sign in ((lo, -1), (hi, 1)):
                corners = []
                for u, v in ((lo, lo), (hi, lo), (hi, hi), (lo, hi)):
                    q = [0, 0, 0]
                    q[axis], q[i], q[j] = end[axis], u[i], v[j]
                    corners.append(q)
                self.face(group, corners, sign * np.eye(3)[axis])


def tower(out, swell=0):
    zs = np.linspace(p['base'], neck, 8)
    out.lathe('tower', [(radius(z) + swell, z) for z in zs], SIDES, 0)


def cabin(out):
    turn = np.pi / 3
    out.lathe('cabin', [(cabin_r, neck), (cabin_r, eave)], 12, turn)
    out.lathe('ledge', [(cabin_r + 1, neck), (cabin_r, neck + .1)], 12, turn)
    for k in range(12):
        x, y, _ = at(turn + k * np.pi / 6, cabin_r + .5, 0)
        out.box('post', x - .45, x + .45, y - .45, y + .45, neck - .5, eave + 1)
    out.lathe('brim', [(cabin_r + .8, eave), (p['brim_r'], p['brim_z'])], 12, turn)
    heights = p['brim_z'] + p['dome_h'] * np.array([0, .15, .45, .75, .93, 1])
    rings = [p['brim_r'], p['d1'], p['d2'], p['d3'], p['d4'], 0]
    out.lathe('dome', list(zip(rings, heights)), 12, turn)
    top = p['brim_z'] + p['dome_h']
    out.lathe('pole', [(.75, top - 1), (.75, p['pole_top'] - 2)], 6, 0)
    ball = [(1.9 * np.sin(a), p['pole_top'] - 1 - 1.6 * np.cos(a)) for a in np.linspace(0, np.pi, 5)]
    out.lathe('ball', ball, 6, 0)


def slide(out):
    ends = [chute(s) for s in np.linspace(0, 1, CHUTE + 1)]
    rows = [{(i, h): at(a, r, z + h) for i, r in enumerate((inn, edge - RIM, edge)) for h in (-1, 0, W)}
            for a, z, inn, edge in ends]
    a = ends[-1][0]
    along = np.array([-np.sin(a), np.cos(a), 0]) * p['tail']
    rows.append({k: q + along for k, q in rows[-1].items()})
    for n, (low, high) in enumerate(zip(rows, rows[1:])):
        a = ends[min(n, CHUTE)][0]
        radial, up = np.array([np.cos(a), np.sin(a), 0]), np.array([0, 0, 1.])
        for group, i, j, toward in (('floor', (0, 0), (1, 0), up), ('inside', (1, 0), (1, W), -radial),
                                    ('rim', (1, W), (2, W), up), ('outside', (2, -1), (2, W), radial),
                                    ('under', (0, -1), (2, -1), -up)):
            out.face(group, [low[i], low[j], high[j], high[i]], toward)
    for row, a, way in ((rows[0], ends[0][0], 1), (rows[-1], ends[-1][0], -1)):
        toward = way * np.array([np.sin(a), -np.cos(a), 0])
        out.face('end', [row[0, -1], row[2, -1], row[2, 0], row[0, 0]], toward)
        out.face('end', [row[1, 0], row[2, 0], row[2, W], row[1, W]], toward)


def cage(out):
    x0, x1 = (MIDDLE[0] + p['cage_' + k] for k in ('x0', 'x1'))
    y1, z0, z1 = MIDDLE[1] + p['cage_y1'], p['cage_z0'], p['cage_z1']
    y0, mid, b = cy + cabin_r * .8, (z0 + z1) / 2 - .5, .55
    for x in (x0, x1):
        out.box('bar', x - b, x + b, y1 - b, y1 + b, z0, z1)
        out.box('bar', x - b, x + b, y0, y1, z1 - 1, z1)
        out.box('bar', x - b, x + b, y0, y1, z0, z0 + 1)
        out.box('panel', x - .2, x + .2, y0, y1, z0, mid)
    xm = (x0 + x1) / 2
    out.box('bar', xm - b, xm + b, y1 - b, y1 + b, z0, z1)
    out.box('bar', x0, x1, y1 - b, y1 + b, z1 - 1, z1)
    out.box('bar', x0, x1, y1 - b, y1 + b, z0, z0 + 1)
    out.box('panel', x0, x1, y1 - .2, y1 + .2, z0, mid)
    out.box('cagefloor', x0, x1, y0, y1, z0 - .5, z0)


def sign(out):
    x = MIDDLE[0] + p['sign_x']
    a0, a1 = (MIDDLE[1] + p['sign_' + k] for k in ('y0', 'y1'))
    b0, b1, arch = (p['sign_' + k] for k in ('z0', 'z1', 'arch'))
    back = x + p['sign_depth']
    ys = np.linspace(a0, a1, 7)
    tops = b1 + arch * (1 - ((ys - (a0 + a1) / 2) / ((a1 - a0) / 2)) ** 2)
    west, up = np.array([-1., 0, 0]), np.array([0, 0, 1.])
    for y, z, v, t in zip(ys, tops, ys[1:], tops[1:]):
        out.face('sign', [(x, y, b0), (x, v, b0), (x, v, t), (x, y, z)], west)
        out.face('signback', [(back, y, b0), (back, v, b0), (back, v, t), (back, y, z)], -west)
        out.face('signtop', [(x, y, z), (x, v, t), (back, v, t), (back, y, z)], up)
        out.face('signunder', [(x, y, b0), (x, v, b0), (back, v, b0), (back, y, b0)], -up)
    for y, way in ((a0, -1), (a1, 1)):
        out.face('signside', [(x, y, b0), (back, y, b0), (back, y, b1), (x, y, b1)], np.array([0, way, 0.]))
        wall = lambda h: cx - np.sqrt(max(radius(h) ** 2 - (y - cy) ** 2, 1)) + .5
        low = b0 - p['bracket']
        for side in (-1, 1):
            out.face('bracket', [(wall(low), y, low), (wall(b0), y, b0), (back, y, b0), (x + 1, y, b0)], np.array([0, side, 0.]))


class Sight:
    """What each of the four pictures can see of the surfaces."""

    def __init__(self, surfaces, images):
        tri = np.array([c[[0, i, i + 1]] for _, c, _ in surfaces for i in range(1, len(c) - 1)])
        self.images = images
        self.depth = []
        for v in range(4):
            turned = quarter(tri, v)
            face, bary, depth = raster.render(turned, raster.camera(0), tuple(np.multiply(CANVAS, ZOOM)), ORIGIN * ZOOM, ZOOM)
            self.depth.append(depth)

    def share(self, corners, v):
        t = np.array([.07, .36, .64, .93])
        u, w = (g.ravel()[:, None] for g in np.meshgrid(t, t))
        a, b, c, d = corners
        points = (a * (1 - u) + b * u) * (1 - w) + (d * (1 - u) + c * u) * w
        flat = quarter(points, v) @ raster.camera(0).T
        big = np.floor((flat[:, :2] + ORIGIN) * ZOOM).astype(int)
        small = np.floor(flat[:, :2] + ORIGIN).astype(int)
        clear = np.abs(self.depth[v][big[:, 1], big[:, 0]] - flat[:, 2]) <= 1.5
        return (clear & (self.images[v][small[:, 1], small[:, 0]] > 0)).mean()

    def colour(self, index, v):
        """Where one picture has a pixel of this palette index, as a place on screen."""
        rows, columns = np.nonzero(self.images[v] == index)
        middle = np.argsort(rows)[len(rows) // 2]
        return np.array([columns[middle], rows[middle]]) - ORIGIN + .5

    def choose(self, corners, normal, views=range(4)):
        best = None
        most = max(shapekit.facing(normal, v) for v in range(4))
        for v in views:
            f = shapekit.facing(normal, v)
            if f < max(.08, .7 * most):
                continue
            turned = quarter(normal, v)
            if (abs(normal[0]) > abs(normal[1])) == (turned[0] > turned[1]):
                f += .03
            share = self.share(corners, v)
            if best is None or f * (.1 + share) > best[0]:
                best = f * (.1 + share), v, share
        return best and best[1:]


def quarters(c):
    m = [(c[i] + c[(i + 1) % 4]) / 2 for i in range(4)]
    o = c.mean(0)
    return [np.array(q) for q in ([c[0], m[0], o, m[3]], [m[0], c[1], m[1], o], [o, m[1], c[2], m[2]], [m[3], o, m[2], c[3]])]


def split(sight, c, normal):
    """(view, corners) pieces of one face. view is None for a piece that no picture shows."""
    found = sight.choose(c, normal)
    if found and found[1] >= .9:
        return [(found[0], c)]
    if max(np.linalg.norm(c - np.roll(c, 1, 0), axis=1)) > 5.5:
        parts = [split(sight, q, normal) for q in quarters(c)]
        if all(len(q) == 1 and q[0][0] == parts[0][0][0] for q in parts):
            return [(parts[0][0][0], c)]
        return [piece for q in parts for piece in q]
    return [(found[0] if found and found[1] >= .75 else None, c)]


def hidden(sight, c, normal, views, sideways):
    """The shortest move along the face to where a picture shows it."""
    across = np.cross(normal, [0, 0, 1]) if abs(normal[2]) < .99 else np.array([1., 0, 0])
    across /= np.linalg.norm(across)
    up = np.cross(normal, across)
    most = max(shapekit.facing(normal, v) for v in range(4))
    views = sorted((v for v in views if shapekit.facing(normal, v) >= .08), key=lambda v: -shapekit.facing(normal, v))
    for distance in range(2, 30, 2):
        for way in (up, -up, across, -across)[:4 if sideways else 2]:
            move = way * distance
            for v in views:
                if sight.share(c + move, v) >= .9 and (sideways or not lit(c + move, sight, v)):
                    return v, move


def lit(c, sight, v):
    """Whether this picture paints the piece mostly in the yellow of its highlight."""
    points = quarter(np.array([c.mean(0), *(c + c.mean(0)) / 2]), v) @ raster.camera(0).T
    x, y = np.floor(points[:, :2] + ORIGIN).astype(int).T
    return np.isin(sight.images[v][y, x], (209, 210, 211, 212)).sum() >= 3


def lay(surfaces, images):
    """Faces for each view, in the form that shapekit.assign gives."""
    sight, out = Sight(surfaces, images), [[], [], [], []]
    seen, unseen = {}, []
    for group, corners, normal in surfaces:
        if len(corners) != 4:
            corners = np.concatenate([corners, corners[-1:].repeat(4 - len(corners), 0)])
        for v, c in split(sight, corners, normal):
            if group in FLAT:
                v = v if v is not None else max(range(4), key=lambda k: shapekit.facing(normal, k))
                out[v].append(('s', ('pixel', sight.colour(FLAT[group], v)), c))
            elif v is None or group == 'tower' and lit(c, sight, v):
                unseen.append((group, c, normal))
            else:
                out[v].append(('s', None, c))
                seen.setdefault(group, []).append((v, c))
    for group, c, normal in unseen:
        near = seen.get(group) or [o for group in seen.values() for o in group]
        v, other = min(near, key=lambda o: np.linalg.norm(o[1].mean(0) - c.mean(0)))
        borrowed = group in ('tower', 'cabin', 'dome', 'outside') and hidden(sight, c, normal, range(4) if group == 'tower' else sorted({o[0] for o in near}), group != 'tower')
        if borrowed:
            out[borrowed[0]].append(('s', ('shift', on_screen(borrowed[1], borrowed[0])), c))
        else:
            out[v].append(('s', ('pixel', sight.colour(206, v) if group == 'tower' else on_screen(other.mean(0), v)), c))
    return out


class Slide(Shape):
    """As Shape, but the slices of the slide share one set of surfaces that lay() has already given to the views."""

    def compile(self):
        places = self.places()
        composed = []
        for v, images in enumerate(VIEWS):
            picture = np.zeros(CANVAS[::-1], int)
            for image in images:
                (x, y), = places[f'{image}/{v}'].values()
                sx, sy, pixels = self.sprites[image]
                yy, xx = np.nonzero(pixels)
                picture[yy + y + sy + ORIGIN[1], xx + x + sx + ORIGIN[0]] = pixels[yy, xx]
            composed.append(picture)
        surfaces, door = Surfaces(), Surfaces()
        for build in (tower, cabin, slide, cage, sign):
            build(surfaces)
        tower(door, .25)
        whole = lay(surfaces, composed)
        doors = {1: [], 2: []}
        for _, c, n in door:
            if n[0] < -.6 * np.hypot(*n[:2]) and c[:, 2].min() < 30:
                v = max((1, 2), key=lambda k: shapekit.facing(n, k))
                doors[v].append(('c', None, c))
        super().compile()
        slices = [(image, v, whole[v]) for v, images in enumerate(VIEWS) for image in images]
        for image, v, faces in slices + [('o15', 1, doors[1]), ('o16', 2, doors[2])]:
            key = f'{image}/{v}'
            (sequence, (x, y)), = places[key].items()
            sx, sy, pixels = self.sprites[image]
            left = x + sx
            faces = [f for f in (shapekit.clipped(f, v, left, left + pixels.shape[1]) for f in faces) if f]
            faces = [f for f in (shapekit.within(f, v, (x + sx, y + sy), pixels.shape) for f in faces) if f]
            self.faces[key] = (image, v, sequence, (x, y), faces)
        return self


shape = Slide('rct2.ride.hskelt')

for view in range(4):
    for frame in range(46):
        s = np.interp(frame, range(0, 46, 5), [.01, .103, .212, .344, .479, .613, .745, .871, .994, 1.07])
        a, z, inn, out = chute(min(s, 1))
        x, y, _ = at(a, (inn + out) / 2 + .5, z)
        past = max(s - 1, 0) * 100
        shape.picture(f'o{23 + 46 * view + frame}', view, Parts().stand(x - np.sin(a) * past, y + np.cos(a) * past))
