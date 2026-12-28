"""Tune the measurements of a ride, stall or prop against the outlines of its pictures.

Usage: python3 tools/fitshape.py NAME [--check] [--rounds N] [--groups N]

Like fitcar.py, for anything that is not a car: it moves every number written with a decimal point (6. is tuned, 6 is
not) and writes the result back into shapes/NAME.py. Pictures that share the same Parts in one view are judged together,
so an object that the game cuts in two still counts as one. A moving ride has many poses; --groups is how many of
them are looked at (default 12, spread evenly). Only outlines count (the gaps in a cut-out panel or
fence cost nothing), so a part inside the outline stays where you put it.
A picture that starts with less than a third right is left out: it shows riders that something else hides."""
import ast
import sys

import numpy as np
from scipy.ndimage import binary_closing
from scipy.spatial import ConvexHull, QhullError

import shapekit
from fitcar import Loose, Numbers, rewrite, tune
from shapekit import ROOT, on_screen


class Grid:
    """Which pixel centres a flat convex outline covers."""

    def __init__(self, low, high):
        self.low = np.floor(low).astype(int) - 10
        self.size = np.ceil(high).astype(int) + 10 - self.low
        self.x, self.y = (np.arange(n) + .5 for n in self.size)

    def outside(self, flat):
        at = flat - self.low
        return (at < 0).any() or (at > self.size).any()

    def cover(self, mask, flat):
        flat = flat - self.low
        try:
            planes = ConvexHull(flat).equations
        except QhullError:
            return
        x0, y0 = np.maximum(np.floor(flat.min(0)).astype(int), 0)
        x1, y1 = np.ceil(flat.max(0)).astype(int) + 1
        x, y = self.x[x0:x1], self.y[y0:y1]
        inside = np.ones((len(y), len(x)), bool)
        for a, b, c in planes:
            inside &= a * x + b * y[:, None] + c <= 0
        mask[y0:y1, x0:x1] |= inside


class Outlines:
    def __init__(self, name, groups):
        self.path, self.groups = f'{ROOT}/shapes/{name}.py', groups
        self.shape = shapekit.Shape(name)
        self.places = self.shape.places()
        self.masks, self.kept, self.spans, self.hidden = {}, {}, None, set()

    def run(self, tree):
        """The pictures of each (Parts, view), for the poses that are looked at."""
        old = shapekit.Part, shapekit.Shape

        def again(name):
            self.shape.pictures = {}
            return self.shape
        shapekit.Part, shapekit.Shape = Loose, again
        try:
            exec(compile(tree, self.path, 'exec'), {'__name__': 'shape'})
        finally:
            shapekit.Part, shapekit.Shape = old
        out = {}
        for key, (image, view, parts, overlay, clip) in self.shape.pictures.items():
            if key in self.places and image in self.shape.sprites and parts.parts and not overlay and not clip:
                out.setdefault((id(parts), view), (parts, view, []))[2].append(image)
        whole = list(out.values())
        poses = list(dict.fromkeys(id(p) for p, _, _ in whole))
        if len(poses) > self.groups:
            poses = {poses[round(i)] for i in np.linspace(0, len(poses) - 1, self.groups)}
        return [w for w in whole if id(w[0]) in set(poses)]

    def game(self, images, view):
        key = view, *images
        if key not in self.masks:
            spots, places = [], self.shape.places()
            for i in images:
                (x, y), (sx, sy, p) = next(iter(places[f'{i}/{view}'].values())), self.shape.sprites[i]
                spots.append((x + sx, y + sy, p != 0))
            grid = Grid(np.min([(x, y) for x, y, _ in spots], 0), np.max([(x + p.shape[1], y + p.shape[0]) for x, y, p in spots], 0))
            mask = np.zeros(grid.size[::-1], bool)
            for x, y, p in spots:
                x, y = np.array((x, y)) - grid.low
                mask[y:y + p.shape[0], x:x + p.shape[1]] |= p
            self.masks[key] = grid, mask, binary_closing(mask, np.ones((3, 3)), 5) & ~mask
        return self.masks[key]

    def score(self, tree, detail=False):
        try:
            laid = self.run(tree)
        except (QhullError, FloatingPointError):
            return np.inf
        spans = np.array([np.ptp(p.points, 0) for parts, _, _ in laid for p in parts.parts])
        if self.spans is None:
            self.spans = spans
        if not detail and (spans < self.spans * .5 - .1).any():
            return np.inf
        each = []
        laid = [w for w in laid if (w[1], *w[2]) not in self.hidden]
        for parts, view, images in laid:
            key = (view, *images, b''.join(p.points.tobytes() for p in parts.parts))
            if key not in self.kept:
                if len(self.kept) > 5000:
                    self.kept.clear()
                grid, mask, gaps = self.game(images, view)
                ours, sheets, away = np.zeros_like(mask), np.zeros_like(mask), 0
                for p in parts.parts:
                    flat = on_screen(p.points, view)
                    away += grid.outside(flat)
                    grid.cover(sheets if p.kind == 'c' and p.planes is None else ours, np.clip(flat, grid.low, grid.low + grid.size - 1))
                ours |= sheets & ~gaps
                self.kept[key] = (ours & mask).sum() / max((ours | mask).sum(), 1) - away
            each.append(self.kept[key])
        if detail:
            return [(images, view, e) for (_, view, images), e in zip(laid, each)]
        return 1 - np.mean(each)


def report(judge, tree):
    each = judge.score(tree, True)
    worst = min(each, key=lambda e: e[2])
    print(f'outline {np.mean([e[2] for e in each]):.1%} over {len(each)} views, worst {worst[2]:.1%} at {" ".join(worst[0])} view {worst[1]}')
    for images, view, e in sorted(each, key=lambda e: e[2])[:6]:
        print(f'  {e:6.1%} {" ".join(images)} view {view}')
    judge.kept.clear()
    judge.hidden |= {(view, *images) for images, view, e in each if e < .33}


def main():
    def option(name, default):
        return int(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default
    judge = Outlines(sys.argv[1], option('--groups', 12))
    tree = ast.parse(open(judge.path).read())
    report(judge, tree)
    if '--check' in sys.argv:
        return
    rewrite(judge.path, tune(judge, tree, option('--rounds', 12)))
    report(judge, ast.parse(open(judge.path).read()))


if __name__ == '__main__':
    main()
