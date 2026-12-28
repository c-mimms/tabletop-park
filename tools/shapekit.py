"""Shapes that the game's own sprites are laid over. shapes/README.md explains how to make one.

Lengths are game units: a tile is 32 across. (0, 0, 0) is the middle of the object's first tile at ground level.
A view is one of the four pictures of an object. View v is the object after v quarter turns (x, y) -> (y, -x)."""
import json
import os
import sys
from multiprocessing import current_process, get_context

import numpy as np
from scipy.ndimage import distance_transform_edt
from scipy.spatial import ConvexHull

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRUE = np.array([1, 1, .8165])
EPS = 1e-3
CORES = 4


def quarter(points, view):
    p = np.asarray(points, float)
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    return np.stack([(x, y, z), (y, -x, z), (-x, -y, z), (-y, x, z)][view & 3], -1)


def on_screen(points, view):
    q = quarter(points, view)
    return np.stack([q[..., 1] - q[..., 0], (q[..., 0] + q[..., 1]) / 2 - q[..., 2]], -1)


TO_CAMERA = [quarter((1, 1, 1), -v & 3) for v in range(4)]


def area(points):
    x, y = np.asarray(points).T
    return (np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))) / 2


def cut(polygon, normal, offset):
    """The parts of a convex polygon outside and inside a plane."""
    side = polygon @ normal - offset
    if (side <= 1e-9).all():
        return None, polygon
    if (side >= -1e-9).all():
        return polygon, None
    outside, inside = [], []
    for i in range(len(polygon)):
        a, b, da, db = polygon[i], polygon[(i + 1) % len(polygon)], side[i], side[(i + 1) % len(polygon)]
        if da >= 0:
            outside.append(a)
        if da <= 0:
            inside.append(a)
        if da * db < 0:
            m = a + (b - a) * da / (da - db)
            outside.append(m), inside.append(m)
    return np.array(outside), np.array(inside)


def subtract(polygons, planes, margin):
    """What is left of the polygons outside a convex volume, and what was in it."""
    left, taken = [], []
    for polygon in polygons:
        pieces, rest = [], polygon
        for normal, offset in planes:
            outside, rest = cut(rest, normal, offset + margin)
            if outside is not None:
                pieces.append(outside)
            if rest is None:
                break
        if rest is None:
            left.append(polygon)
        else:
            left += pieces
            taken.append(rest)
    return left, taken


class Part:
    views = range(4)

    def __init__(self, points, kind, facets=None):
        self.points, self.kind = np.asarray(points, float), kind
        if facets is not None:
            self.facets, self.planes = facets, None
            return
        hull = ConvexHull(self.points)
        groups = {}
        for simplex, equation in zip(hull.simplices, hull.equations):
            groups.setdefault(tuple(np.round(equation, 4)), (equation, set()))[1].update(simplex)
        self.facets, self.planes = [], []
        for equation, corners in groups.values():
            normal, corners = equation[:3], self.points[sorted(corners)]
            across = np.cross(normal, [0, 0, 1] if abs(normal[2]) < .9 else [1, 0, 0])
            up = np.cross(normal, across)
            middle = corners.mean(0)
            order = np.argsort(np.arctan2((corners - middle) @ up, (corners - middle) @ across))
            self.facets.append((normal, corners[order]))
            self.planes.append((normal, -equation[3]))

    def shadow(self, view):
        """The volume behind this part, as planes."""
        if self.planes is None:
            return None
        toward = TO_CAMERA[view]
        planes = [(n, o) for n, o in self.planes if n @ toward > 1e-6]
        flat = on_screen(self.points, view)
        outline = ConvexHull(flat)
        for a, b in outline.simplices:
            normal = np.cross(self.points[b] - self.points[a], toward)
            normal /= np.linalg.norm(normal)
            offset = normal @ self.points[a]
            if (self.points @ normal - offset).mean() > 0:
                normal, offset = -normal, -offset
            planes.append((normal, offset))
        return planes


class Parts:
    """Convex parts that are drawn in the same pictures and so hide each other there.

    Every method takes cut=True for a part with holes in its picture. Without it, gaps are filled in.
    only: for something that turns with the viewer, such as the cabin of a tower. The parts are then for this one view,
    which gets everything it can see, and what it cannot see is left out.
    underside: for something that leaves the ground, such as a ride car. Its bottom is then closed."""

    def __init__(self, only=None, underside=False):
        self.parts, self.stands, self.only, self.underside = [], [], only, underside

    def hull(self, points, cut=False):
        """The smallest convex solid around some points. All other solids are made with this."""
        self.parts.append(Part(points, 'c' if cut else 's'))
        return self

    def box(self, x0, x1, y0, y1, z0, z1, cut=False):
        return self.hull([(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)], cut)

    def taper(self, low, z0, high, z1, cut=False):
        """From one rectangle (x0, x1, y0, y1) at z0 to another at z1: roofs, plinths. A ridge is a rectangle with no width."""
        return self.hull([(x, y, z) for r, z in ((low, z0), (high, z1)) for x in r[:2] for y in r[2:]], cut)

    def prism(self, outline, z0, z1, cut=False):
        """A convex outline of (x, y) points, carried straight up."""
        return self.hull([(x, y, z) for x, y in outline for z in (z0, z1)], cut)

    def ring(self, x, y, r0, r1, z0, z1, sides=12, turn=0, cut=False):
        """A round post, cone or dome slice: radius r0 at z0 and r1 at z1. turn is in degrees."""
        a = np.radians(turn + (np.arange(sides) + .5) * 360 / sides)
        points = [(x + r * np.cos(t), y + r * np.sin(t), z) for r, z in ((r0, z0), (r1, z1)) if r > .01 for t in a]
        return self.hull(points + [(x, y, z) for r, z in ((r0, z0), (r1, z1)) if r <= .01], cut)

    def tube(self, x, y, r, thick, z0, z1, sides=12, turn=0, cut=False):
        """An open ring of wall slabs: the outer radius is r, and you can see into it from above."""
        a = np.radians(turn + (np.arange(sides + 1) + .5) * 360 / sides)
        for t, u in zip(a, a[1:]):
            self.prism([(x + q * np.cos(w), y + q * np.sin(w)) for q in (r, r - thick) for w in (t, u)], z0, z1, cut)
        return self

    def lathe(self, x, y, profile, sides=12, turn=0, cut=False):
        """Rings on top of each other. profile is a list of (radius, z) from the bottom up."""
        for (r0, z0), (r1, z1) in zip(profile, profile[1:]):
            self.ring(x, y, r0, r1, z0, z1, sides, turn, cut)
        return self

    def gable(self, x0, x1, y0, y1, z0, z1, along='x', cut=False):
        """A ridged roof. The ridge at z1 runs along x or y."""
        base = [(x, y, z0) for x in (x0, x1) for y in (y0, y1)]
        x, y = (x0 + x1) / 2, (y0 + y1) / 2
        return self.hull(base + ([(x0, y, z1), (x1, y, z1)] if along == 'x' else [(x, y0, z1), (x, y1, z1)]), cut)

    def bar(self, a, b, width, cut=False):
        """A square bar from a to b."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        along = (b - a) / np.linalg.norm(b - a)
        side = np.cross(along, [0, 0, 1] if abs(along[2]) < .9 else [1, 0, 0])
        side /= np.linalg.norm(side)
        up = np.cross(side, along)
        h = width / 2
        return self.hull([p + side * s + up * t for p in (a, b) for s in (-h, h) for t in (-h, h)], cut)

    def panel(self, corners, cut=True):
        """A flat convex sheet seen from both sides. It hides nothing."""
        p = np.asarray(corners, float)
        normal = np.cross(p[1] - p[0], p[2] - p[0])
        normal /= np.linalg.norm(normal)
        self.parts.append(Part(p, 'c' if cut else 's', [(normal, p), (-normal, p[::-1])]))
        return self

    def fence(self, corners, views=range(4)):
        """A panel with gaps that takes its pixels from these views only, and lets nothing behind it take them."""
        self.panel(corners)
        self.parts[-1].views = views
        p = np.asarray(corners, float)
        normal = np.cross(p[1] - p[0], p[2] - p[0])
        normal *= .05 / np.linalg.norm(normal)
        self.parts[-1].shadow = Part(np.concatenate([p - normal, p + normal]), 'c').shadow
        return self

    def lining(self, points, cut=True):
        """The inside of the smallest convex solid around some points: its floor and walls, no ceiling. It hides nothing."""
        inside = [(-n, p[::-1]) for n, p in Part(points, 'c').facets if n[2] < .01]
        self.parts.append(Part(points, 'c' if cut else 's', inside))
        return self

    def tower(self, profile, x=0, y=0, cut=False):
        """Square slices on top of each other. profile is a list of (half width, z) from the bottom up."""
        for (a, z0), (b, z1) in zip(profile, profile[1:]):
            self.taper((x - a, x + a, y - a, y + a), z0, (x - b, x + b, y - b, y + b), z1, cut)
        return self

    def stand(self, x, y):
        """The whole picture stands upright here and turns to the viewer: for riders and thin poles."""
        self.stands.append((x, y))
        return self

    def moved(self, change):
        """The same parts with every point put through a function of an N x 3 array."""
        out = Parts(self.only, self.underside)
        for p in self.parts:
            out.parts.append(Part(change(p.points), p.kind) if p.planes is not None else None)
            if p.planes is None:
                out.parts.pop()
                out.panel(change(p.points), p.kind == 'c')
        out.stands = list(self.stands)
        return out


def tilt(degrees, centre, axis='y'):
    """For Parts.moved: turn round a level line along x or y, or round an upright one (z), through centre.

    Heights are stretched to true lengths first, so that a tilted part keeps its size."""
    c, s = np.cos(np.radians(degrees)), np.sin(np.radians(degrees))
    a, b = {'x': (1, 2), 'y': (0, 2), 'z': (0, 1)}[axis]
    middle = np.asarray(centre, float)

    def change(points):
        p = (np.asarray(points, float) - middle) * TRUE
        q = p.copy()
        q[..., a], q[..., b] = p[..., a] * c - p[..., b] * s, p[..., a] * s + p[..., b] * c
        return q / TRUE + middle
    return change


def facing(normal, view):
    true = normal / TRUE
    toward = TO_CAMERA[view] * TRUE
    return true @ toward / np.linalg.norm(true) / np.linalg.norm(toward)


def look(k, parts, solids, shadows):
    """What each view shows of one part, and what none of them shows."""
    part, owned, orphans = parts.parts[k], [], []
    for facet, (normal, polygon) in enumerate(part.facets):
        rest = [polygon]
        here = bounds(polygon)
        for j, (planes, box) in enumerate(solids):
            if j != k and planes is not None and meet(here, box):
                rest = subtract(rest, planes, EPS if j < k else -EPS)[0]
        whole = sum(size(p) for p in rest)
        if whole < .2:
            continue
        choices = []
        for v in part.views if parts.only is None else [parts.only]:
            f = facing(normal, v)
            if f < .08:
                continue
            turned = quarter(normal, v)
            if (abs(normal[0]) > abs(normal[1])) == (turned[0] > turned[1]):
                f += .03
            choices.append((f * (.1 + sum(size(p) for p in visible(rest, shadows, k, v)[0]) / whole), v))
        for _, v in sorted(choices, reverse=True):
            seen, rest = visible(rest, shadows, k, v)
            for p in seen:
                if abs(area(on_screen(p, v))) > .1:
                    owned.append((k, v, p, facet))
        if parts.only is None:
            orphans += [(k, normal, p, facet) for p in rest if size(p) > .2]
    return owned, orphans


def assign(parts):
    """Cut the parts into pieces and give each to one view. Returns for each view a list of (kind, source, corners).

    source is None for a piece that shows its own pixels, ('shift', (u, v)) for a hidden piece that shows
    those a little further on, and ('pixel', (u, v)) for one that shows a single pixel."""
    out = [[], [], [], []]
    solids = [(p.planes, bounds(p.points)) for p in parts.parts]
    shadows = [[(p.shadow(v), bounds(on_screen(p.points, v))) for v in range(4)] for p in parts.parts]
    count = len(parts.parts)
    if count > 60 and not current_process().daemon:
        with get_context('fork').Pool(CORES) as pool:
            looks = pool.starmap(look, [(k, parts, solids, shadows) for k in range(count)], 4)
    else:
        looks = [look(k, parts, solids, shadows) for k in range(count)]
    owned, orphans = ([piece for found in looks for piece in found[i]] for i in (0, 1))
    for k, v, p, _ in owned:
        out[v].append((parts.parts[k].kind, None, p))
    while orphans:
        k, normal, p, facet = orphans.pop()
        seen = [o for o in owned if o[0] == k and o[3] == facet]
        borrowed = borrow(p, normal, seen)
        if borrowed is None and seen and size(p) > 20:
            spread = np.linalg.svd(p - p.mean(0))[2][0]
            orphans += [(k, normal, half, facet) for half in cut(p, spread, spread @ p.mean(0)) if half is not None]
            continue
        if borrowed is not None:
            shift, v = borrowed
            out[v].append((parts.parts[k].kind, ('shift', on_screen(shift, v)), p))
            continue
        near = [o for o in owned if o[0] == k] or owned
        if not near or normal[2] < -.5 and p[:, 2].max() < 3 and not parts.underside:
            continue
        middle = p.mean(0)
        _, v, q, _ = min(near, key=lambda o: np.linalg.norm(o[2].mean(0) - middle))
        out[v].append(('s', ('pixel', on_screen(q.mean(0), v)), p))
    for x, y in parts.stands:
        for v in range(4):
            out[v].append(('b', None, np.array([[x, y, 0]])))
    return out


def borrow(polygon, normal, seen):
    """The shortest move along the face that puts a hidden piece wholly on a part that one view shows."""
    across = np.cross(normal, [0, 0, 1]) if abs(normal[2]) < .99 else np.array([1., 0, 0])
    across /= np.linalg.norm(across)
    up = np.cross(normal, across)
    probe = np.concatenate([polygon * .98 + polygon.mean(0) * .02, polygon.mean(0)[None]])
    moves = np.array([way * distance for distance in range(1, 40) for way in (up, -up, across, -across)])
    points = probe[None] + moves[:, None]
    best = None
    for v in sorted({o[1] for o in seen}):
        inside = np.zeros(points.shape[:2], bool)
        for q in (o[2] for o in seen if o[1] == v):
            inward = np.cross(normal, np.roll(q, -1, 0) - q)
            inside |= (points @ inward.T >= (q * inward).sum(1) - .02).all(-1)
        found = np.flatnonzero(inside.all(1))
        if len(found) and (best is None or found[0] < best[0]):
            best = found[0], v
    return best and (moves[best[0]], best[1])


def size(polygon):
    return np.linalg.norm(np.cross(polygon[1:-1] - polygon[0], polygon[2:] - polygon[0]).sum(0)) / 2


def bounds(points):
    return points.min(0), points.max(0)


def meet(a, b):
    return (a[0] <= b[1] + .1).all() and (b[0] <= a[1] + .1).all()


def visible(polygons, shadows, own, view):
    hidden = []
    if not polygons:
        return polygons, hidden
    here = bounds(on_screen(np.concatenate(polygons), view))
    for j, volumes in enumerate(shadows):
        planes, box = volumes[view]
        if j != own and planes is not None and meet(here, box):
            polygons, taken = subtract(polygons, planes, -.02)
            hidden += taken
    return polygons, hidden


class Shape:
    """One object. NAME is its identifier, for example rct2.ride.hhbuild. Its sprites come from out/stand/NAME."""

    def __init__(self, name):
        self.name = name
        folder = f'{ROOT}/out/stand/{name}'
        self.data = json.load(open(f'{folder}/sprites.json'))
        pixels = np.fromfile(f'{folder}/sprites.bin', np.uint8)
        self.sprites = {k: (x, y, pixels[o:o + w * h].reshape(h, w)) for k, (x, y, w, h, o) in self.data['sprites'].items()}
        self.palette = np.array(self.data['palette'], np.uint8)
        self.colours = {int(k): np.array(v) for k, v in self.data['colours'].items()}
        self.pictures = {}
        self.lean = self.swing = None
        self.moving, self.beside, self.nudged = {}, {}, {}

    def picture(self, image, view, parts, overlay=False, clip=False, at=None, beside=None):
        """Lay IMAGE of one view over some parts.

        overlay: the image only adds to another one, so its gaps stay open.
        clip: the image is one upright slice of the object. Only the part of the shape within its width uses it.
        at: the game moves this picture along x and z while the ride runs. The parts are where they belong when the
            picture is drawn at this point.
        beside: the game cut one object into this picture and that one. Both have the same parts; each piece goes to
            the picture that shows it."""
        if at is not None:
            self.moving[f'{image}/{view}'] = tuple(int(n) for n in on_screen(at, view) - (0, 16))
        if beside is not None:
            self.beside[f'{image}/{view}'] = self.beside[f'{beside}/{view}'] = (beside, image)
            self.pictures[f'{beside}/{view}'] = (beside, view, parts, overlay, clip)
        self.pictures[f'{image}/{view}'] = (image, view, parts, overlay, clip)

    def views(self, images, parts, **options):
        """Four images, one for each view, over the same parts."""
        for view, image in enumerate(images):
            self.picture(image, view, parts, **options)

    def nudge(self, view, across, down):
        """Move the pictures of one view, for an object that the game does not turn about its middle."""
        self.nudged[view] = across, down
        for frame in self.data['frames']:
            for d in frame['views'][view - self.data['direction'] & 3]:
                d[1], d[2] = d[1] + across, d[2] + down

    def tiles(self, parts):
        """Large scenery: the game cut the object into one picture for each tile. Each piece goes to the picture that
        shows it."""
        for r, drawn in enumerate(self.data['frames'][0]['views']):
            view = r + self.data['direction'] & 3
            order = tuple(dict.fromkeys(d[0] for d in drawn if d[0] in self.sprites and d[0][0] == 'o'))
            for image in order:
                self.picture(image, view, parts)
                self.beside[f'{image}/{view}'] = order

    def places(self):
        """Where each picture was drawn: {image/view: {sequence: (x, y)}}"""
        out = {}
        for frame in self.data['frames']:
            for r, drawn in enumerate(frame['views']):
                for image, x, y, sequence, *_ in drawn:
                    out.setdefault(f"{image}/{r + self.data['direction'] & 3}", {}).setdefault(sequence, (x, y))
        return {key: dict.fromkeys(at, self.moving[key]) if key in self.moving else at for key, at in out.items()}

    def compile(self):
        places, self.faces = self.places(), {}
        count = {}
        for key in self.pictures:
            for sequence in places.get(key, ()):
                count[sequence] = count.get(sequence, 0) + 1
        groups = {id(p[2]): p[2] for key, p in self.pictures.items() if key in places and p[0] in self.sprites}
        workers = min(CORES, len(groups)) if len(groups) > 8 else 1
        if workers > 1:
            with get_context('fork').Pool(workers) as pool:
                cache = dict(zip(groups, pool.map(assign, groups.values())))
        else:
            cache = {k: assign(p) for k, p in groups.items()}
        for key, (image, view, parts, overlay, clip) in self.pictures.items():
            if key not in places or image not in self.sprites:
                continue
            faces = cache[id(parts)][view]
            if overlay:
                faces = [('c', None, p) if kind == 's' else (kind, None, p) for kind, source, p in faces if source is None]
            sequence = max(places[key], key=lambda s: count[s])
            if clip:
                left = places[key][sequence][0] + self.sprites[image][0]
                faces = [f for f in (clipped(f, view, left, left + self.sprites[image][2].shape[1]) for f in faces) if f]
            x, y = places[key][sequence]
            sx, sy, pixels = self.sprites[image]
            order = [i for i in self.beside.get(key, ()) if i in self.sprites and f'{i}/{view}' in places]
            if len(order) > 1:
                faces = self.shared(faces, view, places, image, order)
            faces = [f for f in (within(f, view, (x + sx, y + sy), pixels.shape) for f in faces) if f]
            self.faces[key] = (image, view, sequence, places[key][sequence], faces)
        return self

    def shared(self, faces, view, places, image, order):
        """The pieces that IMAGE shows, of an object that the game cut into the images of ORDER, the last one on top."""
        spots = []
        for i in order:
            (x, y), (sx, sy, pixels) = next(iter(places[f'{i}/{view}'].values())), self.sprites[i]
            spots.append((1 if i == image else 2, np.array((x + sx, y + sy)), pixels > 0))
        low = np.min([c for _, c, _ in spots], 0) - 40
        high = np.max([c + p.shape[::-1] for _, c, p in spots], 0) + 40
        owner = np.zeros((high - low)[::-1], int)
        for mark, c, p in spots:
            x, y = c - low
            owner[y:y + p.shape[0], x:x + p.shape[1]][p] = mark
        owner = filled(owner)
        out = []
        for kind, source, p in faces:
            if source is not None and source[0] == 'pixel':
                x, y = np.clip(np.floor(source[1] - low).astype(int), 0, high - low - 1)
                out += [(kind, source, p)] if owner[y, x] == 1 else []
            else:
                out += [(kind, source, q) for q in owned_by(p, view, low - (0 if source is None else source[1]), owner)]
        return out

    def write(self):
        os.makedirs(f'{ROOT}/out/home/shapes', exist_ok=True)
        blocks = {}
        for image, view, sequence, place, faces in self.faces.values():
            lines = []
            for kind, source, p in faces:
                if view in self.nudged:
                    source = (source[0] if source else 'shift', np.subtract(source[1] if source else (0, 0), self.nudged[view]))
                words = [kind + ('-' if source is None else source[0][0])]
                words += [f'{n:.2f}' for n in ([] if source is None else source[1])] + [f'{n:.2f}'.rstrip('0').rstrip('.') for n in p.ravel()]
                lines.append(' '.join(words))
            blocks.setdefault('\n'.join(lines), []).append(
                f'picture {image} {view} {sequence}' + (' %d %d' % place if f'{image}/{view}' in self.moving else ''))
        path = f'{ROOT}/out/home/shapes/{self.name}.txt'
        with open(path, 'w') as f:
            if self.lean:
                f.write('lean %g %g\n' % self.lean)
            if self.swing:
                f.write('swing ' + ' '.join(map(str, self.swing)) + '\n')
            for faces, pictures in blocks.items():
                f.write('faces\n' + faces + '\n' + '\n'.join(pictures) + '\n')
        return path


def slide(place, drawn, view):
    """How far along x and z the game has moved a picture that belongs at PLACE and was drawn at DRAWN."""
    across, down = np.subtract(drawn, place)
    x = -across if view < 2 else across
    return np.array([x, 0, np.floor((x if view in (0, 3) else -x) / 2) - down])


def owned_by(polygon, view, low, owner, depth=4):
    """The pieces of a polygon that lie on pixels of OWNER marked 1, cut along whole pixels."""
    flat = on_screen(polygon, view) - low
    x0, y0 = np.maximum(np.floor(flat.min(0)).astype(int), 0)
    x1, y1 = np.maximum(np.minimum(np.ceil(flat.max(0)).astype(int) + 1, owner.shape[::-1]), (x0, y0))
    x0, y0 = min(x0, x1), min(y0, y1)
    x, y = np.meshgrid(np.arange(x0, x1), np.arange(y0, y1))
    a, b = flat, np.roll(flat, -1, 0)
    side = [(q[0] - p[0]) * (y + .5 - p[1]) - (q[1] - p[1]) * (x + .5 - p[0]) for p, q in zip(a, b)]
    inside = np.all(np.array(side) >= 0, 0) | np.all(np.array(side) <= 0, 0)
    marks = owner[y0:y1, x0:x1]
    ours, theirs = inside & (marks == 1), inside & (marks == 2)
    if not ours.any() and not theirs.any():
        cx, cy = np.clip(flat.mean(0).astype(int), 0, np.array(owner.shape[::-1]) - 1)
        return [polygon] if owner[cy, cx] == 1 else []
    if min(ours.sum(), theirs.sum()) <= 1 or not depth:
        return [polygon] if ours.sum() >= theirs.sum() else []
    best = None
    for axis in (0, 1):
        o, t = ours.sum(axis).cumsum(), theirs.sum(axis).cumsum()
        wrong = np.minimum(o, t) + np.minimum(o[-1] - o, t[-1] - t)
        i = int(np.argmin(wrong[:-1]))
        if best is None or wrong[i] < best[0]:
            best = wrong[i], axis, i + 1 + (x0, y0)[axis]
    if best[0] >= min(ours.sum(), theirs.sum()):
        best = None
        for axis in (0, 1):
            o, t = ours.sum(axis).cumsum().astype(float), theirs.sum(axis).cumsum().astype(float)
            mixed = o * t / np.maximum(o + t, 1) + (o[-1] - o) * (t[-1] - t) / np.maximum(o[-1] + t[-1] - o - t, 1)
            i = int(np.argmin(mixed[:-1])) if len(mixed) > 1 else 0
            if best is None or mixed[i] < best[0]:
                best = mixed[i], axis, i + 1 + (x0, y0)[axis]
    _, axis, line = best
    normal = np.array([on_screen(e, view)[axis] for e in np.eye(3)])
    return [piece for half in cut(polygon, normal, low[axis] + line) if half is not None and size(half) > .02
            for piece in owned_by(half, view, low, owner, depth - 1)]


def within(face, view, corner, extent):
    """A cut-out face without what lies beyond the edges of its picture: the engine would repeat the edge there."""
    kind, source, p = face
    if kind != 'c':
        return face
    move = (0, 0) if source is None else source[1]
    for axis in (0, 1):
        normal = np.array([on_screen(e, view)[axis] for e in np.eye(3)])
        low = corner[axis] - move[axis]
        for n, offset in ((normal, low + extent[1 - axis]), (-normal, -low)):
            p = cut(p, n, offset)[1]
            if p is None or size(p) < .05:
                return None
    return kind, source, p


def clipped(face, view, left, right):
    kind, source, p = face
    if source is not None and source[0] == 'pixel':
        return face if left <= source[1][0] < right else None
    if kind == 'b':
        return face
    across = quarter((-1, 1, 0), -view & 3)
    if source is not None:
        left, right = left - source[1][0], right - source[1][0]
    for normal, offset in ((across, right), (-across, -left)):
        p = cut(p, normal, offset)[1]
        if p is None or size(p) < .05:
            return None
    return kind, source, p


def filled(pixels):
    if not (pixels > 0).any():
        return pixels
    i = distance_transform_edt(pixels == 0, return_distances=False, return_indices=True)
    return pixels[i[0], i[1]]
