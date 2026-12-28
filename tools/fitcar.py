"""Tune the measurements of a car against all 16 headings that the game draws.

Usage: python3 tools/fitcar.py NAME [--check] [--rounds N]

You decide which parts a car has and write rough sizes. This moves every number written with a decimal point
(6. is tuned, 6 is not) until the parts match the game's pictures, then writes the numbers back into shapes/NAME.py.
Numbers of the same size on one line, such as -6. and 6., stay a pair.

No part may shrink below half the size you gave it. Two things are scored. Outline: the share of each picture that the parts cover, no more and no less. Colour: each
point of the surface should have the same colour in two headings that both see it, which only holds if it is at the
right depth. --check scores without tuning."""
import ast
import os
import sys

import numpy as np
from scipy.ndimage import gaussian_filter
from scipy.spatial import ConvexHull, QhullError

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import carkit
import shapekit
from shapekit import ROOT

HEADINGS = range(0, 32, 2)
FAR = 1e6


def turned(heading):
    a = -np.radians(heading * 11.25)
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


SCREEN = np.array([[-1, 1, 0], [.5, .5, -1], [1, 1, 1]])
VIEWS = np.array([SCREEN @ turned(h) for h in HEADINGS])
BACK = np.linalg.inv(VIEWS)


class Loose:
    """Stands in for shapekit.Part: only the corners, so that a try costs almost nothing."""
    views, shadow = range(4), None

    def __init__(self, points, kind, facets=None):
        self.points, self.kind, self.planes = np.asarray(points, float), kind, facets is None or None


class Pictures:
    """What the game draws, on one grid for all headings."""

    def __init__(self, shape):
        self.shape = shape
        reach = np.array([(x, y, x + p.shape[1], y + p.shape[0]) for car in shape.data['headings'] for h in HEADINGS
                          for i in car['pictures'][h] if i in shape.sprites for x, y, p in [shape.sprites[i]]])
        self.low = reach[:, :2].min(0) - 3
        self.size = reach[:, 2:].max(0) + 3 - self.low
        x, y = np.meshgrid(np.arange(self.size[0]) + .5 + self.low[0], np.arange(self.size[1]) + .5 + self.low[1])
        self.at = np.stack([x.ravel(), y.ravel()])
        self.kept = {}

    def outside(self, points):
        """Whether a part leaves the pictures, where nothing would count against it."""
        at = np.einsum('vij,nj->vin', VIEWS[:, :2], points)
        low = np.asarray(self.low)[None, :, None]
        return bool((at < low - 2).any() or (at > low + np.asarray(self.size)[None, :, None] + 2).any())

    def layer(self, car, row):
        if (car, row) not in self.kept:
            masks, colours = [], []
            for h in HEADINGS:
                mask = np.zeros(self.size[::-1], bool)
                colour = np.zeros((*self.size[::-1], 3))
                image = self.shape.data['headings'][car]['pictures'][h][row]
                if image in self.shape.sprites:
                    sx, sy, p = self.shape.sprites[image]
                    y, x = np.nonzero(p)
                    mask[y + sy - self.low[1], x + sx - self.low[0]] = True
                    rgb = self.shape.palette[self.shape.colours[row][p[y, x]]] / 255.
                    light = rgb.mean(1, keepdims=True)
                    colour[y + sy - self.low[1], x + sx - self.low[0]] = np.concatenate(
                        [light * .6, rgb[:, :1] - rgb[:, 1:2], rgb[:, 2:] - rgb[:, 1:2]], 1)
                weight = gaussian_filter(mask.astype(float), .7)
                soft = np.stack([gaussian_filter(colour[..., i], .7) for i in range(3)], -1) / np.maximum(weight, 1e-3)[..., None]
                masks.append(mask.ravel()), colours.append(soft.reshape(-1, 3))
            self.kept[car, row] = np.array(masks), np.array(colours)
        return self.kept[car, row]


class Depth:
    """How near the camera each part is, for every pixel of every heading."""

    def __init__(self, pictures):
        self.at, self.kept = pictures.at, {}

    def part(self, part):
        key = part.points.tobytes()
        if key not in self.kept:
            if len(self.kept) > 6000:
                self.kept.clear()
            self.kept[key] = self.flat(part.points) if part.planes is None else self.solid(part.points)
        return self.kept[key]

    def solid(self, points):
        try:
            planes = np.unique(np.round(ConvexHull(points).equations, 6), axis=0)
        except QhullError:
            return np.full((len(VIEWS), self.at.shape[1]), -FAR)
        return self.inside(planes)

    def flat(self, points):
        normal = np.cross(points[1] - points[0], points[2] - points[0])
        normal = normal / np.linalg.norm(normal) * .15
        return self.solid(np.concatenate([points + normal, points - normal]))

    def inside(self, planes):
        n = planes[:, :3] @ BACK
        level = n[..., :2] @ self.at + planes[:, 3][None, :, None]
        slope = n[..., 2:]
        with np.errstate(divide='ignore', invalid='ignore'):
            meets = -level / slope
        near = np.where(slope > 1e-9, meets, np.inf).min(1)
        behind = np.where(slope < -1e-9, meets, -np.inf).max(1)
        open_ = (np.where(abs(slope) <= 1e-9, level, -1) <= 0).all(1)
        return np.where((near >= behind) & open_, near, -FAR).astype(np.float32)

    def all(self, parts):
        out = np.full((len(VIEWS), self.at.shape[1]), -FAR, np.float32)
        for p in parts:
            np.maximum(out, self.part(p), out)
        return out


def agreement(depth, masks, colours, pictures):
    """How far the colours of one surface point differ between a heading and those two and four steps on."""
    total = count = 0
    width, height = pictures.size
    for step in (2, 4):
        for a in range(len(VIEWS)):
            b = (a + step) % len(VIEWS)
            seen = np.flatnonzero((depth[a] > -FAR) & masks[a])
            if not len(seen):
                continue
            points = BACK[a] @ np.concatenate([pictures.at[:, seen], depth[a][None, seen]])
            u, v, d = VIEWS[b] @ points
            x, y = np.floor(u - pictures.low[0]).astype(int), np.floor(v - pictures.low[1]).astype(int)
            ok = (x >= 0) & (x < width) & (y >= 0) & (y < height)
            at = (y * width + x)[ok]
            ok[ok] = (abs(depth[b][at] - d[ok]) < 1.2) & masks[b][at]
            if not ok.any():
                continue
            gap = abs(colours[a][seen[ok]] - colours[b][y[ok] * width + x[ok]]).sum(1)
            total += np.minimum(gap, .5).sum()
            count += ok.sum()
    return total / max(count, 1)


class Judge:
    def __init__(self, name):
        self.name, self.path = name, f'{ROOT}/shapes/{name}.py'
        self.pictures = Pictures(shapekit.Shape(name))
        self.depth = Depth(self.pictures)
        self.rows = {}

    def layers(self, tree):
        """Runs the file and returns the parts of each picture: {(car, row): (parts, what is in front)}"""
        cars = []
        plain = carkit.Car

        class Noted(plain):
            def __init__(self, shape, car=0):
                super().__init__(shape, car)
                self.number = car
                cars.append(self)

        old = shapekit.Part, shapekit.Shape
        shared = self.pictures.shape

        def again(name):
            shared.pictures = {}
            shared.lean = shared.swing = None
            return shared
        shapekit.Part, shapekit.Shape, carkit.Car = Loose, again, Noted
        try:
            exec(compile(tree, self.path, 'exec'), {'__name__': 'shape'})
        finally:
            (shapekit.Part, shapekit.Shape), carkit.Car = old, plain
        out = {}
        for car in cars:
            for row in range(len(car.pictures[0])):
                laid = shared.pictures.get(f'{car.pictures[0][row]}/0')
                if laid:
                    out[car.number, row] = laid[2]
        return out

    def score(self, tree, detail=False):
        layers = self.layers(tree)
        parts = []
        spans = np.concatenate([np.ptp(p.points, 0) for made in layers.values() for p in made.parts])
        if not hasattr(self, 'spans'):
            self.spans = spans
        if not detail and (spans < self.spans * .5 - .1).any():
            return np.inf
        if not detail and any(self.pictures.outside(p.points) for made in layers.values() for p in made.parts):
            return np.inf
        for (car, row), made in layers.items():
            key = car, row, b''.join(p.points.tobytes() for p in made.parts), row and self.body[car]
            if row == 0:
                self.body = getattr(self, 'body', {})
                self.body[car] = key[2]
            if key not in self.rows:
                if len(self.rows) > 3000:
                    self.rows.clear()
                masks, colours = self.pictures.layer(car, row)
                depth = self.depth.all(made.parts)
                if row:
                    hides = self.depth.all(layers[car, 0].parts)
                    depth = np.where(depth > hides, depth, -FAR)
                ours = depth > -FAR
                each = (ours & masks).sum(1) / np.maximum((ours | masks).sum(1), 1)
                self.rows[key] = each, agreement(depth, masks, colours, self.pictures)
            parts.append((car, row, *self.rows[key]))
        if detail:
            return parts
        return np.mean([(1 - each.mean()) + 1.2 * colour for _, _, each, colour in parts])


class Numbers(ast.NodeVisitor):
    """The tunable numbers of a file. Equal ones on one line belong together."""

    def __init__(self, tree):
        self.groups = {}
        self.visit(tree)
        self.groups = list(self.groups.values())

    def visit_Assign(self, node):
        if isinstance(node.targets[0], ast.Attribute):
            return
        self.generic_visit(node)

    def visit_keyword(self, node):
        if node.arg not in ('sides', 'turn'):
            self.generic_visit(node)

    def visit_Constant(self, node):
        if isinstance(node.value, float):
            self.groups.setdefault((node.lineno, node.value), []).append(node)


def tune(judge, tree, rounds):
    groups = Numbers(tree).groups
    start = [g[0].value for g in groups]

    def total():
        return judge.score(tree) + 2e-5 * sum((g[0].value - s) ** 2 for g, s in zip(groups, start))

    best = total()
    steps = np.full(len(groups), 1.)
    chance = np.random.default_rng(1)
    for n in range(rounds):
        before = best
        for i in chance.permutation(len(groups)):
            kept = groups[i][0].value
            for way in (1, -1):
                moved = False
                while True:
                    value = float(groups[i][0].value + way * steps[i])
                    if value < 0 <= kept:
                        break
                    old = groups[i][0].value
                    for node in groups[i]:
                        node.value = value
                    now = total()
                    if now < best - 1e-6:
                        best, moved = now, True
                    else:
                        for node in groups[i]:
                            node.value = old
                        break
                if moved:
                    steps[i] = min(steps[i] * 1.5, 2)
                    break
            else:
                steps[i] = max(steps[i] * .5, .08)
        print(f'  round {n + 1}: {best:.4f}', flush=True)
        if before - best < 2e-4 and steps.max() <= .3:
            break
    return groups


def rewrite(path, groups):
    lines = open(path).read().split('\n')
    for node in sorted((n for g in groups for n in g), key=lambda n: (n.lineno, -n.col_offset)):
        line = lines[node.lineno - 1]
        text = f'{node.value:.1f}'.removesuffix('0')
        text = text[1:] if text.startswith('0.') and text != '0.' else text
        lines[node.lineno - 1] = line[:node.col_offset] + text + line[node.end_col_offset:]
    open(path, 'w').write('\n'.join(lines))


def report(judge, tree):
    for car, row, each, colour in judge.score(tree, True):
        what = f'car {car} ' + (f'riders {row}' if row else 'body')
        print(f'{what}: outline {each.mean():.1%} (cardinal {each[::4].mean():.1%}, between {np.delete(each, [0, 4, 8, 12]).mean():.1%},'
              f' worst {each.min():.1%} at heading {HEADINGS[each.argmin()]}), colour gap {colour:.3f}')


def main():
    name = sys.argv[1]
    judge = Judge(name)
    tree = ast.parse(open(judge.path).read())
    report(judge, tree)
    if '--check' in sys.argv:
        return
    rounds = int(sys.argv[sys.argv.index('--rounds') + 1]) if '--rounds' in sys.argv else 12
    rewrite(judge.path, tune(judge, tree, rounds))
    report(judge, ast.parse(open(judge.path).read()))


if __name__ == '__main__':
    main()
