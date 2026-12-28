"""Give a shape textures of its own. Usage: python3 tools/bake.py NAME...

Reads shapes/NAME.py and writes out/home/rigs/NAME.txt. The parts must come in the same order in every picture. Their
moves are worked out from their corners, so anything that keeps its form becomes one solid that moves. Each texel looks
itself up in every picture that shows it, the light is taken out, and the most common pixel wins. Parts of the same form
and colours share their textures."""
import os
import runpy
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import raster
import shapekit
from rigkit import SUN, SUN_LINE, SUN_STEPS, filled, shaded, unlit, written
from shapekit import ROOT, TRUE, Part, on_screen, quarter

FINE = 2
# Pictures that look different from the others in the same place: an open door, open restraints. They get textures of their own.
APART = {'rct2.ride.simpod': ['o7', 'o11', 'o15'], 'rct2.ride.topsp1': ['o67', 'o68', 'o69']}
# Parts that must not pick up the colour of their neighbours: which solids of the shape have which colours, by their first numbers.
ROOF = 10
ONE_COLOUR = {'rct2.ride.srings': {**dict.fromkeys(range(42), 243), **dict.fromkeys(range(12, 22), 202)},
              'rct2.ride.balln': {ROOF + i: ((22, 46, 226), (58, 166))[i % 2] for i in range(24)}}
RAMP = np.array([0] * 10 + [10 + (i - 10) // 12 * 12 if i < 243 else 243 for i in range(10, 256)])


def fitted(start, end):
    """The move from one set of points to another, as three rows in game units, and how badly it fits."""
    a, b = start * TRUE, end * TRUE
    ca, cb = a.mean(0), b.mean(0)
    u, _, v = np.linalg.svd((a - ca).T @ (b - cb))
    turn = v.T @ np.diag([1, 1, np.sign(np.linalg.det(v.T @ u.T))]) @ u.T
    miss = np.abs((a - ca) @ turn.T + cb - b).max()
    move = cb - turn @ ca
    if miss > .3:
        found = np.linalg.lstsq(np.column_stack([a, np.ones(len(a))]), b, rcond=None)[0].T
        loose = 99 if np.linalg.det(found[:, :3]) < -.01 else np.abs(a @ found[:, :3].T + found[:, 3] - b).max()
        return np.column_stack([found[:, :3] * TRUE / TRUE[:, None], found[:, 3] / TRUE]), max(loose, .31)
    return np.column_stack([turn * TRUE / TRUE[:, None], move / TRUE]), miss


class Side:
    """One flat side of a solid, with a grid of texels over it."""

    def __init__(self, normal, corners):
        true = normal / TRUE
        self.normal, self.corners = true / np.linalg.norm(true), corners
        across = np.cross([0, 0, 1], self.normal) if abs(self.normal[2]) < .99 else np.array([1., 0, 0])
        across /= np.linalg.norm(across)
        down = -np.cross(self.normal, across)
        flat = corners * TRUE @ np.column_stack([across, down])
        low, high = flat.min(0), flat.max(0)
        texel = np.array([1, TRUE[2] if abs(self.normal[2]) < .7 else 1])
        self.size = np.maximum(np.round((high - low) / texel), 1).astype(int)
        self.uv = (flat - low) / np.maximum(high - low, 1e-6) * self.size
        columns, rows = np.meshgrid(np.arange(self.size[0]) + .5, np.arange(self.size[1]) + .5)
        spots = np.column_stack([columns.ravel(), rows.ravel()])
        a, b = self.uv, np.roll(self.uv, -1, 0)
        edge = np.stack([(q[0] - p[0]) * (spots[:, 1] - p[1]) - (q[1] - p[1]) * (spots[:, 0] - p[0]) for p, q in zip(a, b)])
        self.inside = (edge >= -.5).all(0) | (edge <= .5).all(0)
        middle = corners.mean(0)
        points = low + spots / self.size * (high - low)
        self.points = (middle * TRUE + (points - middle * TRUE @ np.column_stack([across, down])) @ np.array([across, down])) / TRUE

    def as_seen(self, view):
        """Swap the grid for the pixels of one picture, so that slanted stripes come over whole."""
        flat = on_screen(self.corners, view)
        low = np.floor(flat.min(0))
        self.size = np.maximum(np.ceil(flat.max(0) - low), 1).astype(int)
        self.uv = flat - low
        columns, rows = np.meshgrid(np.arange(self.size[0]) + .5, np.arange(self.size[1]) + .5)
        spots = np.column_stack([columns.ravel(), rows.ravel()])
        edge = np.stack([(q[0] - p[0]) * (spots[:, 1] - p[1]) - (q[1] - p[1]) * (spots[:, 0] - p[0]) for p, q in zip(self.uv, np.roll(self.uv, -1, 0))])
        self.inside = (edge >= -.5).all(0) | (edge <= .5).all(0)
        to_side = np.linalg.lstsq(np.column_stack([self.uv, np.ones(len(flat))]), self.corners, rcond=None)[0]
        self.points = np.column_stack([spots, np.ones(len(spots))]) @ to_side


class Piece:
    """Solids that are drawn by the same pictures. frames: a list of ({view: picture}, solids)."""

    def __init__(self, shape, frames, places, sequences):
        self.shape, self.frames, self.places, self.sequences = shape, frames, places, sequences
        self.colour = ONE_COLOUR.get(shape.name, {})
        first = frames[0][1]
        riders = {later(row[n], s) for car in shape.data.get('headings') or () for row in car['pictures'] for n in range(1, len(row))
                  for s in range(max(car.get('moves', 0), 1))}
        # Pooling and one_ramp make up for parts that move. What stands still shows itself in full.
        apart = len(frames) == 1 or not riders.isdisjoint(i for images in frames[0][0].values() for i in images)  # each seat has a shirt of its own
        self.whole = len(frames) == 1 and not shape.data.get('headings')
        self.leaders, self.member = [], []
        for part in first:
            for i, leader in enumerate(self.leaders):
                if not apart and leader.kind == part.kind and leader.points.shape == part.points.shape and len(leader.facets) == len(part.facets) \
                        and (leader.planes is None) == (part.planes is None) and fitted(leader.points, part.points)[1] < .03:
                    self.member.append(i)
                    break
            else:
                self.member.append(len(self.leaders))
                self.leaders.append(part)
        self.settle()

    def settle(self):
        self.moves, worst = [], 0
        for k, i in enumerate(self.member):
            found = [fitted(self.leaders[i].points, solids[k].points) for _, solids in self.frames]
            self.moves.append(np.array([m for m, _ in found]))
            worst = max(worst, max(miss for _, miss in found))
        self.worst = worst
        self.still = [all(np.abs(m - m[0]).max() < .02 for m, own in zip(self.moves, self.member) if own == i) for i in range(len(self.leaders))]
        self.sides = [[Side(n, p) for n, p in leader.facets] for leader in self.leaders]

    def look(self):
        self.taken = {}
        self.gather()
        if self.whole:
            for i, sides in enumerate(self.sides):
                for j, side in enumerate(sides):
                    if self.seen[i][j] and abs(side.normal[2]) > (.1 if len(sides) <= 8 else .99):
                        self.taken[i, j] = self.by_worth(i, j)[0][1]
            for (i, j), view in self.taken.items():
                self.sides[i][j].as_seen(view)
            self.gather()

    def gather(self):
        self.votes = [[np.zeros((len(s.points), 256), np.float32) for s in sides] for sides in self.sides]
        self.clear = [[np.zeros(len(s.points), np.float32) for s in sides] for sides in self.sides]
        self.best = [[(0, None, 0) for _ in sides] for sides in self.sides]
        self.seen = [[[] for _ in sides] for sides in self.sides]
        self.colours = [{} for _ in self.member]
        self.lit = []
        for frame, (pictures, _) in enumerate(self.frames):
            for view, images in pictures.items():
                self.watch(frame, view, images)

    def watch(self, frame, view, images):
        toward = np.array([1, 1, 2 ** .5 * TRUE[2]])
        toward /= np.linalg.norm(toward)
        shown, triangles, owner = [], [], []
        for k, i in enumerate(self.member):
            move = self.moves[k][frame]
            for j, side in enumerate(self.sides[i]):
                corners = side.corners @ move[:, :3].T + move[:, 3]
                a, b = (corners[1] - corners[0]) * TRUE, (corners[2] - corners[0]) * TRUE
                normal = np.cross(a, b)
                normal = quarter(normal / max(np.linalg.norm(normal), 1e-9), view)
                facing = normal @ toward
                if facing < .02:
                    continue
                flat = quarter(corners, view)
                triangles += [(flat[0], flat[n], flat[n + 1]) for n in range(1, len(flat) - 1)]
                owner += [len(shown)] * (len(flat) - 2)
                shown.append((k, i, j, move, normal, facing))
        if not shown:
            return
        triangles, owner = np.array(triangles), np.array(owner + [-1])
        camera = raster.camera(0)
        screen = triangles @ camera[:2].T
        low = np.floor(screen.min((0, 1))) - 3
        size = np.ceil((screen.max((0, 1)) - low + 3) * FINE).astype(int)
        drawn = owner[raster.render(triangles, camera, size, -low * FINE, FINE)[0]]
        layers = []
        for image in images:
            x, y = self.places[f'{image}/{view}'][self.sequences[f'{image}/{view}']]
            sx, sy, pixels = self.shape.sprites[image]
            layers.append((np.array([x + sx, y + sy]), pixels))
        for n, (k, i, j, move, normal, facing) in enumerate(shown):
            side = self.sides[i][j]
            at = on_screen(side.points @ move[:, :3].T + move[:, 3], view)
            spot = np.clip(np.floor((at - low) * FINE).astype(int), 2, size - 3)
            here = drawn[spot[:, 1], spot[:, 0]] == n
            if not here.any() or facing < .1:
                continue
            firm = sum((drawn[spot[:, 1] + dy, spot[:, 0] + dx] == n).astype(float) for dx, dy in ((2, 0), (-2, 0), (0, 2), (0, -2))) / 4
            pixel = np.zeros(len(at), int)
            for corner, pixels in layers:
                c = np.floor(at - corner).astype(int)
                ok = (c >= 0).all(1) & (c < pixels.shape[::-1]).all(1)
                found = pixels[np.where(ok, c[:, 1], 0), np.where(ok, c[:, 0], 0)] * ok
                pixel = np.where(found > 0, found, pixel)
            weight = here * side.inside * facing ** 2 * (.05 + firm ** 2)
            steps = SUN_STEPS * max(0, normal @ SUN)
            known = pixel >= 10
            if k in self.colour:
                pixel = np.where(np.isin(RAMP[pixel], self.colour[k]), pixel, 0)
                weight = weight * (pixel > 0)
            plain = np.where(known, unlit(np.maximum(pixel, 10), int(round(steps))), 0)
            rows = np.flatnonzero(known & (weight > 0))
            self.votes[i][j][rows, plain[rows]] += weight[rows]
            self.clear[i][j] += weight * ~known
            score = weight[rows].sum()
            if self.whole and score > 0:
                self.seen[i][j].append((score, view, np.where(known & (weight > 0), pixel, 0), int(round(steps)), firm))
            if score > self.best[i][j][0]:
                self.best[i][j] = score, np.where(known & (weight > 0), pixel, 0), int(round(steps))
            if len(rows) > 6:
                ramps = RAMP[pixel[rows]]
                usual = np.bincount(ramps).argmax()
                own = pixel[rows][ramps == usual]
                self.lit.append((i, j, usual, normal, own.mean() - usual, len(own)))

    def paint(self):
        """The textures of every side: plain and drawn, or None for a side that nobody can see."""
        out = []
        for i, sides in enumerate(self.sides):
            common = sum((v.sum(0) for v in self.votes[i]), np.zeros(256))
            row = []
            for j, side in enumerate(sides):
                votes, clear = self.votes[i][j], self.clear[i][j]
                total = votes.sum(1)
                if total.sum() == 0:
                    row.append(None if self.buried(i, side) or common.sum() == 0 else ([[common.argmax()]], [[common.argmax()]]))
                    continue
                if self.whole:
                    row.append(self.as_drawn(i, j, side, common, clear > total))
                    continue
                ramps = np.stack([votes[:, r:r + 12 if r < 243 else 256].sum(1) for r in np.unique(RAMP[10:])], 1)
                ramp = np.unique(RAMP[10:])[ramps.argmax(1)]
                shades = np.stack([votes[t, r:r + 12] if r < 243 else np.pad(votes[t, r:], (0, 1))[:12] for t, r in enumerate(ramp)])
                usual = ramp + (shades.cumsum(1) >= shades.sum(1, keepdims=True) / 2).argmax(1)
                _, first, steps = self.best[i][j]
                flattest = unlit(np.maximum(first, 10), steps)
                grainy = (first > 0) & (self.still[i] | (RAMP[flattest] == ramp) & (abs(flattest - usual) <= 3))
                plain = np.where(total > 0, np.where(grainy, flattest, usual), 0)
                share = common_share(votes)
                if (share > .08).sum() >= 5 and len(self.frames) > 1:
                    drawn = np.where(first > 0, first, shaded(np.maximum(usual, 10), steps))
                    first = np.where(first > 0, self.one_ramp(drawn), 0)
                    plain = np.where(total > 0, unlit(self.one_ramp(drawn), steps), 0)
                short, long = sorted(side.size)
                bar = (share > .08).sum() < 5 and share.max() > .5 and (short <= 6 and long >= 3 * short or long >= 6 * short)
                if bar:
                    plain = evened(plain, votes, side.size, share)
                hole = side.inside & (clear > total) & (self.leaders[i].kind == 'c') & (not bar)
                shape = side.size[::-1]
                plain, first = filled(plain.reshape(shape)), np.where(first > 0, first, shaded(np.maximum(usual, 10), steps)).reshape(shape)
                hole = hole.reshape(shape)
                row.append((np.where(hole, 0, plain), np.where(hole, 0, np.where(plain > 0, first, 0))))
            out.append(row)
        return out

    def by_worth(self, i, j):
        """The pictures of a side, from the best lit one that shows most of it."""
        seen = self.seen[i][j]
        most = max(score for score, *_ in seen)
        flat = len(self.sides[i]) <= 8  # on a round thing the light would pick another picture for every other side
        return sorted(seen, key=lambda s: (s[1] == self.taken.get((i, j)), s[0] > most * .6, s[3] * flat, s[0]), reverse=True)

    def as_drawn(self, i, j, side, common, clear):
        """The pixels of the best picture of a side, with the gaps from the others, and how far it was lit."""
        seen = self.by_worth(i, j)
        whole = np.bincount(RAMP, common, 256) / common.sum()
        steps, out = seen[0][3], np.zeros(len(side.points), int)
        for _, _, pixel, lit, firm in seen:
            share = np.bincount(RAMP[pixel[pixel > 0]], minlength=256) / max((pixel > 0).sum(), 1)
            strays = (firm < .6) & ((share[RAMP[pixel]] < .06) | (whole[RAMP[pixel]] < .04))
            moved = np.where((pixel >= 226) & (pixel < 243), pixel, np.where(pixel > 0, np.clip(pixel + steps - lit, RAMP[pixel], RAMP[pixel] + 11), 0))
            out = np.where((out == 0) & ~strays, moved, out)
        if not out.any():
            out = seen[0][2]
        shape = side.size[::-1]
        out = np.where((side.inside & clear & (self.leaders[i].kind == 'c')).reshape(shape), 0, filled(out.reshape(shape)))
        return out, out, steps

    def one_ramp(self, pixels):
        """Stone and the like is a mix of many colours that only add up in the light they were drawn in. Give it one."""
        rgb = self.shape.palette.astype(float)
        mean = rgb[pixels].mean(0)
        ramps = [r for r in np.unique(RAMP[10:]) if r not in (46, 202, 243)]
        best = min(ramps, key=lambda r: ((rgb[r:r + 12] - mean) ** 2).sum(1).min())
        return best + np.abs(rgb[best:best + 12].mean(1)[None] - rgb[pixels].mean(1)[:, None]).argmin(1)

    def buried(self, i, side):
        """Whether a side lies inside the other solids whenever it can."""
        k = self.member.index(i)
        spots = side.points[side.inside] if side.inside.any() else side.points
        spots = spots + side.normal * .15 / TRUE
        for frame in {0, len(self.frames) // 2}:
            move, covered = self.moves[k][frame], np.zeros(len(spots), bool)
            there = spots @ move[:, :3].T + move[:, 3]
            for other, solid in enumerate(self.frames[frame][1]):
                if other != k and solid.planes is not None:
                    covered |= np.all([there @ n <= o + .01 for n, o in solid.planes], 0)
            covered |= there[:, 2] < .3
            if not covered.all():
                return False
        return True


def common_share(votes):
    """How much of a side each colour ramp has, by the number of its first colour."""
    share = np.bincount(RAMP, votes.sum(0), 256)
    return share / share.sum()


def evened(plain, votes, size, share):
    """A thin bar keeps one shade along its length, give or take one, since its pixels never line up exactly."""
    ramp = share.argmax()
    top = min(ramp + 12, 256)
    columns, rows = np.meshgrid(np.arange(size[0]), np.arange(size[1]))
    lanes = (columns if size[0] < size[1] else rows).ravel()
    out = plain.copy()
    for lane in np.unique(lanes):
        mine = lanes == lane
        counts = votes[mine, ramp:top].sum(0)
        if counts.sum() == 0:
            counts = votes[:, ramp:top].sum(0)
        middle = ramp + (counts.cumsum() >= counts.sum() / 2).argmax()
        own = RAMP[plain] == ramp
        rare = share[RAMP[plain]] < .2
        out[mine & own] = np.clip(plain[mine & own], max(middle - 1, ramp), min(middle + 1, top - 1))
        out[mine & ~own & rare & (plain > 0)] = middle
    return out


def pieces_of(shape):
    places = shape.places()
    count = {}
    for key in shape.pictures:
        for sequence in places.get(key, ()):
            count[sequence] = count.get(sequence, 0) + 1
    sequences = {key: max(at, key=lambda s: count.get(s, 0)) for key, at in places.items()}
    frames, order = {}, []
    for key, (image, view, parts, *_) in shape.pictures.items():
        if key not in places or image not in shape.sprites or parts.stands or not parts.parts:
            continue
        images = [i for i in shape.beside.get(key, (image,)) if f'{i}/{view}' in places]
        if id(parts) not in frames:
            frames[id(parts)] = ({}, parts.parts)
            order.append(id(parts))
        before = frames[id(parts)][0].get(view, ())
        layered = any(set(before + tuple(images)) <= {d[0] for d in f['views'][view]} for f in shape.data['frames'])
        frames[id(parts)][0][view] = tuple(dict.fromkeys(before + tuple(images))) if layered else tuple(images)
    pieces, made = {}, []
    for pictures, solids in (frames[i] for i in order):
        first = pictures.get(0, ('',))[0]
        form = first if first in APART.get(shape.name, ()) else '', *((p.kind, p.points.shape, p.planes is None) for p in solids)
        for group in pieces.get(form, []):
            tried = [fitted(a.points, b.points)[1] for a, b in zip(group[0][1], solids)]
            if np.mean(np.array(tried) < .3) > .5 and {sequences[f'{i[0]}/{v}'] for v, i in pictures.items() if v == 0} <= {sequences[f'{i[0]}/{v}'] for v, i in group[0][0].items()}:
                group.append((pictures, solids))
                break
        else:
            group = [(pictures, solids)]
            pieces.setdefault(form, []).append(group)
            made.append(group)
    # The pictures after a car's own one show its wheels further round. Each has its own textures on the same solids.
    turning = {image: car['moves'] for car in shape.data.get('headings') or () for row in car['pictures'] for image in row if car.get('moves', 0) > 1}
    for group in list(made):
        own = [i for pictures, _ in group for images in pictures.values() for i in images]
        for step in range(1, min(turning.get(i, 1) for i in own)):
            for image in own:
                for v in range(4):
                    if f'{image}/{v}' in places:
                        places[f'{later(image, step)}/{v}'], sequences[f'{later(image, step)}/{v}'] = places[f'{image}/{v}'], sequences[f'{image}/{v}']
            made.append([({v: tuple(later(i, step) for i in images) for v, images in pictures.items()}, solids) for pictures, solids in group])
    return [Piece(shape, group, places, sequences) for group in made]


def later(image, step):
    return f'o{int(image[1:]) + step}'


def sunlight(pieces):
    """How well the light of the first ride explains this one, beside the best light for it."""
    seen, base = [], {}
    for p, piece in enumerate(pieces):
        for i, j, ramp, normal, shade, weight in piece.lit:
            seen.append((base.setdefault((p, i, j, ramp), len(base)), *normal, shade, min(weight, 60)))
    if not seen:
        return
    group, normals, shade, weight = np.array(seen)[:, 0].astype(int), np.array(seen)[:, 1:4], np.array(seen)[:, 4], np.array(seen)[:, 5]
    total = np.bincount(group, weight)

    def centred(x):
        return x - (np.bincount(group, x * weight) / total)[group]

    def fit(around, up):
        a, e = np.radians(around), np.radians(up)
        x = centred(np.maximum(0, normals @ [np.cos(a) * np.cos(e), np.sin(a) * np.cos(e), np.sin(e)]))
        y = centred(shade)
        s = (x * y * weight).sum() / max((x * x * weight).sum(), 1e-9)
        return np.sqrt(((y - s * x) ** 2 * weight).sum() / weight.sum()), s

    flat = np.sqrt((centred(shade) ** 2 * weight).sum() / weight.sum())
    (miss, s), a, e = min(((fit(a, e), a, e) for a in range(0, 360, 10) for e in range(0, 90, 10)), key=lambda f: f[0][0])
    print(f'  light: no light misses by {flat:.2f} shades, ours by {fit(140, 40)[0]:.2f} (strength {fit(140, 40)[1]:.1f}), best {miss:.2f} from {a} around, {e} up, strength {s:.1f}')


def bake(name):
    made = []
    keep = shapekit.Shape.__init__

    def noted(self, *args):
        keep(self, *args)
        made.append(self)
    shapekit.Shape.__init__ = noted
    runpy.run_path(f'{ROOT}/shapes/{name}.py')
    shapekit.Shape.__init__ = keep
    pieces = pieces_of(made[-1])
    textures, lines, faces = {}, [], 0
    for piece in pieces:
        piece.look()
        painted = piece.paint()
        pictures = [p.get(0) for p, _ in piece.frames]
        moving = made[-1].moving.get(f'{pictures[0][0]}/0')
        lines.append(f"piece {piece.sequences[f'{pictures[0][0]}/0']}" + (' %d %d' % moving if moving else ''))
        lines.append('shows ' + ' '.join(p[-1] if p else f'none{n}' for n, p in enumerate(pictures)))
        lines.append('replaces ' + ' '.join(sorted({i for p, _ in piece.frames for images in p.values() for i in images})))
        together = {}
        for i in range(len(piece.leaders)):
            moves = [piece.moves[k] for k, m in enumerate(piece.member) if m == i]
            moves = [m[:1] if np.abs(m - m[0]).max() < .02 else m for m in moves]
            together.setdefault(tuple(m.round(4).tobytes() for m in moves), (moves, []))[1].append(i)
        for moves, leaders in together.values():
            lines.append('part')
            lines += ['at ' + ' '.join(f'{n:.4f}'.rstrip('0').rstrip('.') for n in m.ravel()) for m in moves]
            for i in leaders:
                for side, paint in zip(piece.sides[i], painted[i]):
                    if paint is None:
                        continue
                    plain, drawn = (np.asarray(p, np.uint8) for p in paint[:2])
                    lit = paint[2] if len(paint) > 2 else -1
                    if not plain.any():
                        continue
                    number = textures.setdefault((plain.shape, plain.tobytes(), drawn.tobytes(), lit), len(textures))
                    uv = side.uv / side.size * plain.shape[::-1]
                    numbers = ' '.join(f'{n:.3f}'.rstrip('0').rstrip('.') for c, t in zip(side.corners, uv) for n in (*c, *t))
                    lines.append(f"face {number} {'s' if plain.all() else 'c'} {len(uv)} {numbers}")
                    faces += len(moves)
        print(f'  {len(piece.frames)} pictures, {len(piece.member)} solids of {len(piece.leaders)} kinds, moves fit within {piece.worst:.2f}')
    sunlight(pieces)
    written(name, [SUN_LINE] + [f'texture {s[1]} {s[0]} {p.hex()} {d.hex()}' + (f' {lit}' if lit >= 0 else '') for s, p, d, lit in textures] + lines)
    sure = [v.max(1).sum() / v.sum() for piece in pieces for sides in piece.votes for v in sides if v.sum()]
    print(f'  a texel looks the same in {np.mean(sure):.0%} of its pictures')
    print(f'{name}: {len(textures)} textures of {sum(s[0] * s[1] for s, *_ in textures)} pixels, {faces} faces')


if __name__ == '__main__':
    sys.path.insert(0, f'{ROOT}/shapes')
    for name in sys.argv[1:]:
        bake(name)
