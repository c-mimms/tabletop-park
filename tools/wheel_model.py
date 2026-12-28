"""Parametric Ferris wheel. The axle runs along y. Lengths are in units of 32 per tile, true scale.
A part is (name, vertices, faces, uv, moves). moves: 'spin' turns with the wheel, 'seat' is carried but stays level, 'still' is fixed.
Spin and seat parts are drawn 16 times; still parts once. Vertices are relative to the hub, or to the seat's pivot."""
import numpy as np

COPIES, STEPS = 16, 8
Z = .8165
TEXEL = 2 ** .5

DEFAULT = dict(
    hub=79.4, rim_r=58.5, half=8.0, rim_w=1.1, spoke_w=.85, tie_w=.85, tie1=15.5, tie2=30.5, tie3=43.5,
    axle_r=1.7, cap_r=2.6, axle_y=9.5,
    seat_y=6.8, back_x=1.3, back_z=2.8, rear_x=2.0, rear_z=-2.3, front_x=-1.5, front_z=-1.6, foot_x=-4.6, foot_z=-4.0,
    rail_w=.8, bar_x=-3.2, bar_z=1.8, bar_w=.6, plate=2.4,
    leg_top_y=9.8, leg_foot_x=29.3, leg_foot_y=12.9, foot_height=2.5, leg_w=1.5, leg_foot_w=2.1, ring_r=2.9, ring_w=.7,
    leg_top_x=2.0, leg_top_z=-1.5, base_x=3.5, base_y=2.5, base_h=.8)


class Parts:
    def __init__(self):
        self.items = []

    def add(self, name, v, quads, uv, moves):
        v, quads, uv = np.asarray(v, float), np.asarray(quads), np.asarray(uv, float)
        self.items.append((name, v, np.concatenate([quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]]),
                           np.concatenate([uv[:, [0, 1, 2]], uv[:, [0, 2, 3]]]), moves))

    def bar(self, name, a, b, ra, moves, rb=None, sides=6, caps=False):
        a, b, rb = np.asarray(a, float), np.asarray(b, float), ra if rb is None else rb
        d = (b - a) / np.linalg.norm(b - a)
        p = np.cross(d, [0, 1, 0] if abs(d[1]) < .9 else [1, 0, 0])
        p /= np.linalg.norm(p)
        q = np.cross(d, p)
        t = (np.arange(sides) + .5) * 2 * np.pi / sides
        ring = np.cos(t)[:, None] * p + np.sin(t)[:, None] * q
        v = np.concatenate([a + ring * ra, b + ring * rb])
        i, j = np.arange(sides), (np.arange(sides) + 1) % sides
        n = max(1, round(np.linalg.norm(b - a) * TEXEL))
        uv = [[(0, k), (0, k + 1), (n, k + 1), (n, k)] for k in range(sides)]
        self.add(name, v, np.stack([i, j, j + sides, i + sides], -1), uv, moves)
        if caps:
            for end, c, s in ((a, 0, -1), (b, sides, 1)):
                w = np.concatenate([[end], v[c:c + sides]])
                tri = [[0, 1 + k, 1 + (k + 1) % sides, 0] for k in range(0, sides)]
                r = max(ra, rb)
                local = np.stack([(w - end) @ p + r, (w - end) @ q + r], -1) * TEXEL
                self.add(f'{name}_end{s}', w, tri if s > 0 else [t[::-1] for t in tri], local[np.array(tri if s > 0 else [t[::-1] for t in tri])], moves)

    def slab(self, name, line, half, moves, thick=.3):
        """A folded board: line is a list of (x, z), extruded across y, closed on all sides."""
        line = np.asarray(line, float)
        for k, (a, b) in enumerate(zip(line[:-1], line[1:])):
            d = (b - a) / np.linalg.norm(b - a)
            n = np.array([-d[1], d[0]]) * thick
            w, h = 2 * half * TEXEL, max(1, np.linalg.norm(b - a) * TEXEL)
            uv = [[(0, 0), (w, 0), (w, h), (0, h)]]
            for side, s in (('a', 1), ('b', -1)):
                p, q = a + n * s, b + n * s
                v = [(p[0], -half, p[1]), (p[0], half, p[1]), (q[0], half, q[1]), (q[0], -half, q[1])]
                quad = [[0, 1, 2, 3]] if s < 0 else [[3, 2, 1, 0]]
                self.add(f'{name}{k}{side}', v, quad, uv if s < 0 else [uv[0][::-1]], moves)
            corner = lambda e, y, s: ((a, b)[e][0] + n[0] * s, y, (a, b)[e][1] + n[1] * s)
            t, middle = 2 * thick * TEXEL, np.array([(a + b)[0] / 2, 0, (a + b)[1] / 2])
            edges = [[corner(0, y, -1), corner(1, y, -1), corner(1, y, 1), corner(0, y, 1)] for y in (-half, half)]
            edges += [[corner(e, -half, -1), corner(e, half, -1), corner(e, half, 1), corner(e, -half, 1)] for e in (0, 1)]
            for j, (v, long) in enumerate(zip(edges, (h, h, w, w))):
                v, around = np.array(v), np.array([(0, 0), (long, 0), (long, t), (0, t)])
                outward = np.cross(v[1] - v[0], v[2] - v[0]) @ (v.mean(0) - middle) > 0
                order = [0, 1, 2, 3] if outward else [3, 2, 1, 0]
                self.add(f'{name}{k}edge{j}', v, [order], [around[order]], moves)

    def box(self, name, lo, hi, moves):
        (a, b, c), (d, e, f) = lo, hi
        for k, q in enumerate(([(a, e, c), (a, b, c), (a, b, f), (a, e, f)], [(d, b, c), (d, e, c), (d, e, f), (d, b, f)],
                               [(a, b, c), (d, b, c), (d, b, f), (a, b, f)], [(d, e, c), (a, e, c), (a, e, f), (d, e, f)],
                               [(a, b, f), (d, b, f), (d, e, f), (a, e, f)], [(a, e, c), (d, e, c), (d, b, c), (a, b, c)])):
            q = np.array(q)
            w, h = np.linalg.norm(q[1] - q[0]) * TEXEL, np.linalg.norm(q[3] - q[0]) * TEXEL
            self.add(f'{name}{k}', q, [[0, 1, 2, 3]], [[(0, 0), (w, 0), (w, h), (0, h)]], moves)

    def plate(self, name, outline, y, moves, thick=.25):
        o = np.asarray(outline, float)
        lo = o.min(0)
        for s in (-1, 1):
            v = np.column_stack([o[:, 0], np.full(len(o), y + s * thick), o[:, 1]])
            quad = [[0, 1, 2, 3]] if s < 0 else [[3, 2, 1, 0]]
            self.add(f'{name}{"+" if s > 0 else "-"}', v, quad, ((o - lo) * TEXEL)[np.array(quad)], moves)


def build(**changes):
    p = {**DEFAULT, **changes}
    parts, R, half = Parts(), p['rim_r'], p['half']
    step = 2 * np.pi / COPIES
    at = lambda r, y, a=0: (r * np.cos(a), y, r * np.sin(a))
    for side, y in (('L', -half), ('R', half)):
        parts.bar('rim' + side, at(R, y), at(R, y, step), p['rim_w'], 'spin')
        parts.bar('spoke' + side, at(1, y), at(R, y), p['spoke_w'], 'spin', sides=4)
    for k in (1, 2, 3):
        parts.bar(f'tie{k}', at(p[f'tie{k}'], -half), at(p[f'tie{k}'], half), p['tie_w'], 'spin', sides=4)

    w = p['seat_y']
    back, rear = (p['back_x'], p['back_z']), (p['rear_x'], p['rear_z'])
    front, foot = (p['front_x'], p['front_z']), (p['foot_x'], p['foot_z'])
    parts.slab('seat', [back, rear, front, foot], w, 'seat')
    parts.bar('rail', (back[0], -w, back[1]), (back[0], w, back[1]), p['rail_w'], 'seat', sides=4, caps=True)
    parts.bar('lapbar', (p['bar_x'], -w, p['bar_z']), (p['bar_x'], w, p['bar_z']), p['bar_w'], 'seat', sides=4, caps=True)
    e = p['plate']
    for side, y in (('L', -(w + half) / 2), ('R', (w + half) / 2)):
        parts.plate('bracket' + side, [(rear[0], rear[1]), (rear[0] - .3, e * .8), (p['bar_x'], p['bar_z']), (-e * .5, -e * .9)], y, 'seat')

    a = p['axle_y']
    parts.bar('axle', (0, -a, 0), (0, a, 0), p['axle_r'], 'still', sides=8)
    for side, s in (('L', -1), ('R', 1)):
        parts.bar('cap' + side, (0, s * (half - .5), 0), (0, s * a, 0), p['cap_r'], 'still', sides=8, caps=True)
    down = p['foot_height'] * Z - p['hub'] * Z
    for side, s in (('L', -1), ('R', 1)):
        y, t = s * p['leg_top_y'], np.arange(9) * np.pi / 4
        for k in range(8):
            c = lambda i: (p['ring_r'] * np.cos(t[i]), y, p['ring_r'] * np.sin(t[i]))
            parts.bar(f'ring{side}', c(k), c(k + 1), p['ring_w'], 'still', sides=4)
        for end, x in (('n', -1), ('p', 1)):
            f = np.array([x * p['leg_foot_x'], s * p['leg_foot_y'], down])
            top = np.array([x * p['leg_top_x'], y, p['leg_top_z']])
            parts.bar(f'leg{side}{end}', top, f, p['leg_w'], 'still', rb=p['leg_foot_w'])
            parts.box(f'base{side}{end}', f - [p['base_x'], p['base_y'], p['base_h']], f + [p['base_x'], p['base_y'], 0], 'still')
    return parts.items, p


def is_support(name):
    return name.startswith(('ring', 'leg', 'base'))


def turn(copy, frame):
    """Angle of a section, in radians. The wheel turns backwards by 1/128 of a circle per frame."""
    return 2 * np.pi * (copy / COPIES - frame / (COPIES * STEPS))


def place(v, moves, copy, frame, p, points=True):
    """Move points (or normals) from a part's own space into the ride's, true scale, hub at the origin."""
    a = turn(copy, frame)
    c, s = np.cos(a), np.sin(a)
    if moves == 'spin':
        return np.stack([c * v[..., 0] - s * v[..., 2], v[..., 1], s * v[..., 0] + c * v[..., 2]], -1)
    if moves == 'seat' and points:
        return v + [p['rim_r'] * c, 0, p['rim_r'] * s]
    return v


def assemble(items, p, frame=0):
    """Return triangles in game units (z in height units), and for each triangle its part, copy and source face."""
    T, P, C, F = [], [], [], []
    for k, (_, v, f, _, moves) in enumerate(items):
        for copy in range(1 if moves == 'still' else COPIES):
            w = place(v, moves, copy, frame, p) * [1, 1, 1 / Z] + [0, 0, p['hub']]
            T.append(w[f]); P.append(np.full(len(f), k)); C.append(np.full(len(f), copy)); F.append(np.arange(len(f)))
    return np.concatenate(T), np.concatenate(P), np.concatenate(C), np.concatenate(F)
