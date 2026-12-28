"""Parametric spiral slide. Units: 32 per tile; z is in game height units (true height = z * 0.8165).
Each part is (name, vertices Nx3, faces Mx3, face uv Mx3x2). uv is in texels of that part's own texture."""
import numpy as np

DEFAULT = dict(
    cx=-0.1, cy=-1.4, base=6.0,
    r0=19.9, r1=18.6, r2=16.9, r3=14.7, r4=12.3, r5=11.6, neck=71.0,
    cabin_r=11.6, eave=93.5, brim_r=13.2, brim_z=97.0, d1=12.2, d2=10.6, d3=7.6, d4=4.0, dome_h=11.0, pole_top=125.5,
    end_z=8.0, pitch=31.7, out_r=27.6, out_slope=0.145, wall=6.0, start=90.0, turns=2.0, tail=2.0,
    cage_x0=-8.0, cage_x1=7.3, cage_y1=15.5, cage_z0=63.0, cage_z1=92.5,
    sign_x=-26.0, sign_y0=-8.0, sign_y1=7.0, sign_z0=28.0, sign_z1=35.0, sign_arch=3.0, sign_depth=3.5, bracket=9.0)

TOWER_W, SEG = 144, 48
PX = 2 ** .5


class Parts:
    def __init__(self):
        self.items = []

    def add(self, name, v, quads, uv):
        v, quads, uv = np.asarray(v, float), np.asarray(quads), np.asarray(uv, float)
        faces = np.concatenate([quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]])
        fuv = np.concatenate([uv[:, [0, 1, 2]], uv[:, [0, 2, 3]]])
        self.items.append((name, v, faces, fuv))

    def sheet(self, name, grid, u, v, flip=False):
        """grid: rows x cols x 3 points; u per column, v per row."""
        R, C = grid.shape[:2]
        i = np.arange(R * C).reshape(R, C)
        q = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
        U, V = np.meshgrid(u, v)
        t = np.stack([U, V], -1).reshape(-1, 2)[q]
        if flip:
            q, t = q[:, ::-1], t[:, ::-1]
        self.add(name, grid.reshape(-1, 3), q, t)

    def box(self, name, lo, hi, sides='xXyYzZ'):
        (a, b, c), (d, e, f) = lo, hi
        faces = {'x': [(a, e, c), (a, b, c), (a, b, f), (a, e, f)], 'X': [(d, b, c), (d, e, c), (d, e, f), (d, b, f)],
                 'y': [(a, b, c), (d, b, c), (d, b, f), (a, b, f)], 'Y': [(d, e, c), (a, e, c), (a, e, f), (d, e, f)],
                 'z': [(a, e, c), (d, e, c), (d, b, c), (a, b, c)], 'Z': [(a, b, f), (d, b, f), (d, e, f), (a, e, f)]}
        for s in sides:
            p = np.array(faces[s])
            w, h = np.linalg.norm(p[1] - p[0]) * PX, np.linalg.norm(p[3] - p[0])
            self.add(name + ':' + s, p, [[0, 1, 2, 3]], [[(0, 0), (w, 0), (w, h), (0, h)]])


def revolve(parts, name, profile, cx, cy, seg=SEG, width=TOWER_W, vs=None, flip=False):
    t = np.linspace(0, 2 * np.pi, seg + 1)
    g = np.stack([np.stack([cx + r * np.cos(t), cy + r * np.sin(t), np.full_like(t, z)], -1) for r, z in profile])
    parts.sheet(name, g, t / (2 * np.pi) * width, [z for _, z in profile] if vs is None else vs, flip)


def tower_radius(p, z):
    knots = p['base'] + (p['neck'] - p['base']) * np.linspace(0, 1, 6)
    from scipy.interpolate import PchipInterpolator
    return PchipInterpolator(knots, [p[f'r{i}'] for i in range(6)], extrapolate=True)(z)


def helix(p, s):
    """s runs 0 (top) to 1 (bottom). Returns angle in radians and floor height."""
    a = np.radians(p['start'] + 360 * p['turns'] * (s - 1))
    return a, p['end_z'] + p['pitch'] * p['turns'] * (1 - s)


def build(**changes):
    p = {**DEFAULT, **changes}
    parts, cx, cy = Parts(), p['cx'], p['cy']
    post_r = p['cabin_r'] + .5
    zs = np.linspace(p['base'], p['neck'], 14)
    revolve(parts, 'tower', [(tower_radius(p, z), z) for z in zs], cx, cy)
    half = np.pi / 12

    def ring(r, z, n=12, turn=0.0):
        t = np.arange(n + 1) * 2 * np.pi / n + turn
        return np.stack([cx + r * np.cos(t), cy + r * np.sin(t), np.full(n + 1, z)], -1)

    turn = np.pi / 4 + half
    u12 = np.arange(13) * 8.0
    parts.sheet('cabin', np.stack([ring(p['cabin_r'], p['neck'], turn=turn), ring(p['cabin_r'], p['eave'], turn=turn)]), u12, [0, p['eave'] - p['neck']])
    parts.sheet('ledge', np.stack([ring(post_r + .5, p['neck'], turn=turn), ring(p['cabin_r'], p['neck'], turn=turn)]), u12, [0, 1])
    for k in range(12):
        a = turn + k * 2 * np.pi / 12
        c, w = np.array([cx, cy]) + post_r * np.array([np.cos(a), np.sin(a)]), .45
        parts.box('post', (c[0] - w, c[1] - w, p['neck'] - .5), (c[0] + w, c[1] + w, p['eave'] + 1), 'xXyY')
    revolve(parts, 'brim', [(post_r + .3, p['eave']), (p['brim_r'], p['brim_z'])], cx, cy, vs=[0, max(1, p['brim_z'] - p['eave'])])
    rings = [p['brim_r'], p['d1'], p['d2'], p['d3'], p['d4'], 1e-3]
    heights = p['brim_z'] + p['dome_h'] * np.array([0, .15, .45, .75, .93, 1])
    revolve(parts, 'dome', list(zip(rings, heights)), cx, cy, vs=np.concatenate([[0], np.cumsum(np.hypot(np.diff(heights), np.diff(rings)))]) * 1.4)
    top = p['brim_z'] + p['dome_h']
    revolve(parts, 'pole', [(.75, top - 1), (.75, p['pole_top'] - 2)], cx, cy, seg=6, width=6)
    ball = [(1.9 * np.sin(a) + 1e-3, p['pole_top'] - 1 - 1.6 * np.cos(a)) for a in np.linspace(0, np.pi, 6)]
    revolve(parts, 'ball', ball, cx, cy, seg=8, width=12)

    n = int(48 * p['turns']) + 1
    a, z = helix(p, np.linspace(0, 1, n))
    out = p['out_r'] - p['out_slope'] * z
    inn = tower_radius(p, np.clip(z, p['base'], p['neck'])) - .6
    d = np.stack([np.cos(a), np.sin(a)], -1)

    def line(r, h):
        pts = np.column_stack([cx + d[:, 0] * r, cy + d[:, 1] * r, z + h])
        end = pts[-1] + np.array([-np.sin(a[-1]), np.cos(a[-1]), 0]) * p['tail']
        return np.vstack([pts, end])

    U = np.arange(n + 1) * 4.5
    W = p['wall']
    floor, lip = line(out - .7, 0), line(out - .7, W)
    parts.sheet('chute_floor', np.stack([line(inn, 0), floor]), U, [0, 8], flip=True)
    parts.sheet('chute_inside', np.stack([floor, lip]), U, [0, W], flip=True)
    parts.sheet('chute_rim', np.stack([lip, line(out, W)]), U, [0, 1], flip=True)
    parts.sheet('chute_outside', np.stack([line(out, -1), line(out, W)]), U, [0, W + 1])
    parts.sheet('chute_under', np.stack([line(inn, -1), line(out, -1)]), U, [0, 8])
    for k in (0, -1):
        q = np.array([line(inn, -1)[k], line(out, -1)[k], line(out, 0)[k], line(inn, 0)[k]])
        parts.add('chute_end', q, [[0, 1, 2, 3]], [[(0, 0), (8, 0), (8, 1), (0, 1)]])
        q = np.array([line(out - .7, 0)[k], line(out, 0)[k], line(out, W)[k], line(out - .7, W)[k]])
        parts.add('chute_end', q, [[0, 1, 2, 3]], [[(0, 0), (1, 0), (1, 1), (0, 1)]])

    x0, x1, y1, z0, z1 = (p['cage_' + k] for k in ('x0', 'x1', 'y1', 'z0', 'z1'))
    y0, mid, b = cy + p['cabin_r'] * .8, (z0 + z1) / 2 - .5, .55
    for x in (x0, x1):
        parts.box('cage_bar', (x - b, y1 - b, z0), (x + b, y1 + b, z1))
        parts.box('cage_bar', (x - b, y0, z1 - 1), (x + b, y1, z1))
        parts.box('cage_bar', (x - b, y0, z0), (x + b, y1, z0 + 1))
    xm = (x0 + x1) / 2
    parts.box('cage_bar', (xm - b, y1 - b, z0), (xm + b, y1 + b, z1))
    parts.box('cage_bar', (x0, y1 - b, z1 - 1), (x1, y1 + b, z1))
    parts.box('cage_bar', (x0, y1 - b, z0), (x1, y1 + b, z0 + 1))
    parts.box('cage_panel', (x0 - .2, y0, z0), (x0 + .2, y1, mid), 'xX')
    parts.box('cage_panel', (x1 - .2, y0, z0), (x1 + .2, y1, mid), 'xX')
    parts.box('cage_panel', (x0, y1 - .2, z0), (x1, y1 + .2, mid), 'yY')
    parts.box('cage_floor', (x0, y0, z0 - .5), (x1, y1, z0), 'zZ')

    sx, a0, a1, b0, b1, arch = (p['sign_' + k] for k in ('x', 'y0', 'y1', 'z0', 'z1', 'arch'))
    ys = np.linspace(a1, a0, 9)
    top = b1 + arch * (1 - ((ys - (a0 + a1) / 2) / ((a1 - a0) / 2)) ** 2)
    col = lambda x, h: np.column_stack([np.full(9, x), ys, h])
    u = np.linspace(0, (a1 - a0) * PX, 9)
    back = sx + p['sign_depth']
    parts.sheet('sign_face', np.stack([col(sx, np.full(9, b0)), col(sx, top)]), u, [0, b1 + arch - b0])
    parts.sheet('sign_top', np.stack([col(sx, top), col(back, top)]), u, [0, back - sx])
    parts.sheet('sign_under', np.stack([col(sx, np.full(9, b0)), col(back, np.full(9, b0))]), u, [0, back - sx], flip=True)
    for y, s in ((a0, 'y'), (a1, 'Y')):
        parts.box('sign_side', (sx, y, b0), (back, y, b1), s)
        wall = lambda h: cx - np.sqrt(max(tower_radius(p, h) ** 2 - (y - cy) ** 2, 1)) + .5
        low = b0 - p['bracket']
        q = np.array([[wall(low), y, low], [wall(b0), y, b0], [back, y, b0], [sx + 1, y, b0]])
        uv = np.stack([(q[:, 0] - sx) * PX, q[:, 2] - low], -1)
        parts.add('bracket', q, [[0, 1, 2, 3], [3, 2, 1, 0]], [uv, uv[::-1]])
    parts.sheet('sign_back', np.stack([col(back, np.full(9, b0)), col(back, top)]), u, [0, b1 + arch - b0], flip=True)
    return parts.items, p
