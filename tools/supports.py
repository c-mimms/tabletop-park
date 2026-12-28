"""Ride supports as solid beams, coloured with the shades of the game's own pictures.

supports.py            write shapes/track/supports.txt and print how well each picture is matched
supports.py SHEET.png IMAGE...   also draw the game's pictures above the models

Lengths are game units from the point the picture is painted at: for wooden supports the back corner of the tile,
for metal ones the pole. Every model describes the picture as rotation 0 shows it."""
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

import rct2

ROOT = Path(__file__).resolve().parent.parent
TRUE_HEIGHT = .8165
CAMERA = np.array([.6124, .6124, .5])
SLOPES = 22
MAIN_COLOUR = 243  # the first shade that the game repaints in a ride's own colour


def quarter(points, turns):
    points = np.asarray(points, float)
    for _ in range(turns):
        points = np.stack([32 - points[..., 1], points[..., 0], points[..., 2]], -1)
    return points


def sides(low, high):
    """The four upright sides between two outlines of the same number of corners, seen from outside."""
    n = len(low)
    return [np.array([low[i], low[(i + 1) % n], high[(i + 1) % n], high[i]]) for i in range(n)]


def upright(points):
    return points if normal(points)[2] >= 0 else points[::-1]


def normal(points):
    p = np.asarray(points, float) * [1, 1, TRUE_HEIGHT]
    n = np.cross(p[1] - p[0], p[2] - p[0])
    return n / max(np.linalg.norm(n), 1e-9)


def post(x, y, low, high, half=1.):
    corners = [(x - half, y - half), (x + half, y - half), (x + half, y + half), (x - half, y + half)]
    return sides([(*c, low) for c in corners], [(*c, high) for c in corners])


def beam(a, b, width=2., deep=2., underside=False):
    """A beam whose top runs from A to B."""
    a, b = np.array(a, float), np.array(b, float)
    along = b - a
    across = np.array([-along[1], along[0], 0]) / np.hypot(*along[:2]) * width / 2
    down = np.array([0, 0, deep])
    top = [a - across, b - across, b + across, a + across]
    out = [np.array(top), np.array([a - across - down, b - across - down, b - across, a - across]),
           np.array([b + across - down, a + across - down, a + across, b + across])]
    if underside:
        out.append(np.array([p - down for p in top[::-1]]))
    return out


def path(low, high, rise0, rise1, steps):
    """The height of a side beam along the tile, like the track above it."""
    t = np.linspace(0, 1, steps + 1)
    return t, (2*t**3 - 3*t**2 + 1)*low + (t**3 - 2*t**2 + t)*rise0 + (3*t**2 - 2*t**3)*high + (t**3 - t**2)*rise1


def frame(z, cross=True):
    out = beam((0, 1, z), (32, 1, z)) + beam((0, 31, z), (32, 31, z)) + beam((1, 0, z), (1, 32, z)) + beam((31, 0, z), (31, 32, z))
    if cross:
        out += beam((16, 0, z), (16, 32, z)) + beam((0, 16, z), (32, 16, z))
    return out


def truss(along_x, height):
    out = frame(height)
    for x in (1, 31):
        for y in (1, 31):
            out += post(x, y, 0, height - 2)
    reach = height
    if along_x:
        out += beam((1, 0, 2), (1, 32, 2))
        for y in (1, 31):
            out += beam((32, y, 1), (32 - reach, y, reach + 1), 1.4, 3)
    else:
        out += beam((0, 1, 2), (32, 1, 2))
        for x in (1, 31):
            out += beam((x, 32, 1), (x, 32 - reach, reach + 1), 1.4, 3)
    return out


def corner(turns, height):
    out = beam((0, 1, height), (32, 1, height)) + beam((1, 0, height), (1, 32, height)) + beam((31, 1, height), (1, 31, height))
    if height > 2:
        for x, y in ((1, 1), (31, 1), (1, 31)):
            out += post(x, y, 0, height - 2)
        middle = 31 - 30 * height / 32
        out += beam((31, 1, 2), (middle, 32 - middle, height), 1.4, 3) + beam((1, 31, 2), (32 - middle, middle, height), 1.4, 3)
    return [quarter(f, TURNS[turns]) for f in out]


# How far quarter() turns a model that keeps the back corner so that it keeps corner N.
TURNS = [0, 3, 2, 1]
# And one that climbs towards x = 0 so that it climbs in direction N.
CLIMBS = [0, 3, 2, 1]

# Low end, high end, slope at each, how many beams cross between the ends, straight pieces in a side.
FLAT, GENTLE, STEEP = 0, 16, 64
TRANSITIONS = [
    (0, 8, FLAT, GENTLE, 1, 3), (8, 16, GENTLE, FLAT, 1, 3), (8, 24, GENTLE, GENTLE, 1, 1),
    (8, 40, GENTLE, STEEP, 1, 3), (8, 40, STEEP, GENTLE, 1, 3), (8, 72, STEEP, STEEP, 2, 1),
    (0, 16, GENTLE, GENTLE, 0, 1), (0, 24, FLAT, STEEP, 1, 4), (8, 32, STEEP, FLAT, 1, 4)]
RAILWAY = [(0, 8, FLAT, GENTLE, 0, 3), (8, 16, GENTLE, FLAT, 0, 3), (8, 24, GENTLE, GENTLE, 0, 1)]


def climb(shape, direction, deck=False):
    low, high, rise0, rise1, middles, steps = shape
    t, z = path(low, high, rise0, rise1, steps)
    at = lambda s: np.interp(s, t, z)
    out = []
    if deck:
        out += [upright(np.array([(32 - 32*t[i], 2, z[i]), (32 - 32*t[i], 30, z[i]), (32 - 32*t[i+1], 30, z[i+1]), (32 - 32*t[i+1], 2, z[i+1])]))
                for i in range(steps)]
    for y in (1, 31):
        for i in range(steps):
            out += beam((32 - 32*t[i], y, z[i]), (32 - 32*t[i + 1], y, z[i + 1]))
    for n in range(middles + 2):
        s = np.clip(n / (middles + 1), 1/32, 31/32)
        ends = 32*s - 1, 32*s + 1
        out += slab(32 - ends[0], 32 - ends[1], 0, 32, at(ends[0]/32), at(ends[1]/32))
    for x, s in ((31, 0), (1, 1)):
        for y in (1, 31):
            if at(s) > 2:
                out += post(x, y, 0, at(s) - 1)
    return [quarter(f, CLIMBS[direction]) for f in out]


def slab(x0, x1, y0, y1, z0, z1, deep=2):
    """A beam along y that tilts with the slope it lies on."""
    top = upright(np.array([(x0, y0, z0), (x0, y1, z0), (x1, y1, z1), (x1, y0, z1)]))
    down = np.array([0, 0, deep])
    return [top] + sides(top - down, top)


A, B = 9, 23  # where the mine supports' posts stand


def level(along_x, z, width=1.6, deep=1.6):
    out = []
    for at in (A, B):
        if along_x:
            out += beam((0, at, z), (32, at, z), width, deep) + beam((at, A, z), (at, B, z), width, deep)
        else:
            out += beam((at, 0, z), (at, 32, z), width, deep) + beam((A, at, z), (B, at, z), width, deep)
    return out


def mine(along_x, height):
    out = []
    for z in range(16, height + 1, 16):
        out += level(along_x, z)
    for x in (A, B):
        for y in (A, B):
            out += post(x, y, 0, height - 1, .8)
    return out


def mine_corner(turns, height):
    out = []
    for z in range(16, height + 1, 16) if height > 2 else [2]:
        out += beam((0, A, z), (32, A, z), 1.6, 1.6) + beam((A, 0, z), (A, 32, z), 1.6, 1.6) + beam((B, A, z), (A, B, z), 1.6, 1.6)
        out += beam((B, 0, z), (B, A, z), 1.6, 1.6) + beam((0, B, z), (A, B, z), 1.6, 1.6)
    if height > 2:
        for x, y in ((A, A), (B, A), (A, B)):
            out += post(x, y, 0, height - 1, .8)
    return [quarter(f, TURNS[turns]) for f in out]


def mine_climb(shape, direction):
    low, high, rise0, rise1, _, steps = shape
    t, z = path(low, high, rise0, rise1, steps)
    at = lambda x: np.interp((32 - x) / 32, t, z)
    out = []
    for y in (A, B):
        for i in range(steps):
            out += beam((32 - 32*t[i], y, z[i]), (32 - 32*t[i + 1], y, z[i + 1]), 1.6, 1.6)
        for x in (A, B):
            out += post(x, y, 0, at(x) - 1, .8) if at(x) > 2 else []
    for x in (A, B):
        out += slab(x + .8, x - .8, A, B, at(x + .8), at(x - .8), 1.6)
    curve = path(low, high, rise0, rise1, 32)
    for bar in range(16, int(at(A)) - 4, 16):
        out += beam((A, A, bar), (A, 32, bar), 1.6, 1.6)
        if at(B) > bar + 2:
            out += beam((B, A, bar), (B, 32, bar), 1.6, 1.6)
        for y in (A, B):
            out += beam((A, y, bar), (min(B, 32 - 32*np.interp(bar, curve[1], curve[0])), y, bar), 1.6, 1.6)
    return [quarter(f, CLIMBS[direction]) for f in out]


def pole(radius, low, high, corners):
    turn = np.radians(np.arange(corners) * 360 / corners + 45)
    ring = np.stack([np.cos(turn), np.sin(turn)], 1) * radius
    return sides([(*c, low) for c in ring], [(*c, high) for c in ring]) + [np.array([(*c, high) for c in ring])]


def box(x0, x1, y0, y1, z0, z1):
    ring = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return sides([(*c, z0) for c in ring], [(*c, z1) for c in ring]) + [np.array([(*c, z1) for c in ring]),
                                                                       np.array([(*c, z0) for c in ring[::-1]])]


def mound(low, high, bottom, top):
    ring = np.array([(-1, -1), (1, -1), (1, 1), (-1, 1)])
    return sides([(*c * low, bottom) for c in ring], [(*c * high, top) for c in ring])


OWN = ['c-'] * 4
# First pictures of each kind of pole, one per length and then one with a joint: size, corners, size of the joint.
POLES = [('tubes', (3209, 3226), 3, 6, 4.4), ('fork', (3262,), 1.41, 4, 3), ('boxed', (3317,), 2.83, 4, 4.6),
         ('coated', (3353,), 2.83, 4, 4.6), ('stick', (3658,), 1.1, 4, 2.4)]
LENGTHS = 16


def metal():
    for kind, firsts, size, corners, joint in POLES:
        for first in firsts:
            for length in range(1, LENGTHS + 2):
                high = min(length, LENGTHS)
                faces = pole(size, 0, high, corners)
                if length > LENGTHS:
                    faces += pole(joint, 7, 9, corners)
                yield kind, [first + length - 1], faces
    for first, x, y in ((3141, 2, 4), (3158, 2, 4), (3175, 4, 2), (3192, 4, 2)):
        for length in range(1, LENGTHS + 2):
            yield 'thick', [first + length - 1], box(-x, x, -y, y, 0, min(length, LENGTHS))[:5]
    for length in range(1, LENGTHS + 2):
        high = min(length, LENGTHS)
        lattice = box(-3.75, 3.75, -3.75, 3.75, 0, high)
        yield 'truss', [3123 + length], lattice[:4], ['cs 7.5 3.75', 'c-', 'c-', 'cs -7.5 3.75']
    yield 'footing', list(range(3243, 3262)), pole(3, 2, 6, 6) + mound(4.75, 4.75, -8, 1) + mound(4.75, 3, 1, 3)
    for first in (3334,):
        yield 'footing', list(range(first, first + 19)), pole(2.83, 2, 6, 4) + mound(4.75, 4.75, -8, 1) + mound(4.75, 3, 1, 3)
    for first in (3279, 3298):
        legs = beam((0, 0, 6), (6, 0, 0), 2, 2) + beam((0, 0, 6), (0, 6, 0), 2, 2)
        yield 'legs', [first], pole(1.41, 0, 6, 4) + legs
        yield 'legs', list(range(first + 1, first + 19)), pole(1.41, 0, 6, 4)
    for first, wide, deep, short, long in ((3370, 3, 6, 16, 27), (3374, 2, 3, 15, 26), (3386, 3, 3, 16, 27)):
        for n, length in enumerate((short, long)):
            yield 'cross', [first + 2 * n], box(-1.5, length, -wide / 2, wide / 2, -deep, 0)
            yield 'cross', [first + 2 * n + 1], box(-wide / 2, wide / 2, -1.5, length, -deep, 0)
    for along_x, along_y, wide, length in ((3378, 3379, 7, 19), (3380, 3381, 5, 31), (3382, 3383, 5, 19), (3384, 3385, 7, 31)):
        yield 'cross', [along_x], box(-3, length - 3, -wide / 2, wide / 2, -6, 0)
        yield 'cross', [along_y], box(-wide / 2, wide / 2, -3, length - 3, -6, 0)


def wooden():
    for along_x, (full, half, flat, slope), first in ((True, (3392, 3393, 3395, 3536), 0), (False, (3390, 3391, 3394, 3514), 1)):
        yield 'wood', [full], truss(along_x, 32)
        yield 'wood', [half, *range(slope, slope + SLOPES)], truss(along_x, 16)
    yield 'wood', [3394], frame(2)
    for n in range(4):
        full = 3558 + 3 * n
        yield 'wood', [full], corner(n, 32)
        yield 'wood', [full + 1, *range(3570 + SLOPES * n, 3570 + SLOPES * (n + 1))], corner(n, 16)
        yield 'wood', [full + 2], corner(n, 2)
        for kind, shape in enumerate(TRANSITIONS):
            yield 'wood', [3465 + 4 * kind + n], climb(shape, n)
        for kind, shape in enumerate(RAILWAY):
            yield 'wood', [3501 + 4 * kind + n], climb(shape, n, True), OWN[:shape[5]]
    yield 'wood', [3513], frame(8) + sum((post(x, y, 0, 6) for x in (1, 31) for y in (1, 31)), [])
    for along_x, full, half, flat, slope in ((True, 3677, 3678, 3680, 3739), (False, 3675, 3676, 3679, 3717)):
        yield 'mine', [full], mine(along_x, 32)
        yield 'mine', [half, *range(slope, slope + SLOPES)], mine(along_x, 16)
        yield 'mine', [flat], level(along_x, 2)
    for n in range(4):
        full = 3761 + 3 * n
        yield 'mine', [full], mine_corner(n, 32)
        yield 'mine', [full + 1, *range(3773 + SLOPES * n, 3773 + SLOPES * (n + 1))], mine_corner(n, 16)
        yield 'mine', [full + 2], mine_corner(n, 2)
        for kind, shape in enumerate(TRANSITIONS):
            if kind < 6:
                yield 'mine', [3681 + 4 * kind + n], mine_climb(shape, n)
        yield 'wood', [3705 + n], climb(TRANSITIONS[6], n)


def outline(faces):
    """Which face each pixel shows in rotation 0, and the screen position of the first pixel."""
    left, top, size = -40, -100, (160, 90)
    owner = np.full(size, -1)
    depth = np.full(size, -1e9)
    ys, xs = np.mgrid[0:size[0], 0:size[1]]
    px, py = xs + left + .5, ys + top + .5
    for i, f in enumerate(faces):
        if normal(f) @ CAMERA < 1e-3:
            continue
        sx, sy = f[:, 1] - f[:, 0], (f[:, 0] + f[:, 1]) / 2 - f[:, 2]
        d = (f * [1, 1, TRUE_HEIGHT]) @ CAMERA
        inside = np.ones(size, bool)
        for a in range(len(f)):
            b = (a + 1) % len(f)
            inside &= (sx[b] - sx[a]) * (py - sy[a]) - (sy[b] - sy[a]) * (px - sx[a]) <= 1e-6
        if not inside.any():
            continue
        plane = np.linalg.lstsq(np.c_[sx, sy, np.ones(len(f))], d, rcond=None)[0]
        here = plane[0] * px + plane[1] * py + plane[2]
        nearer = inside & (here > depth)
        owner[nearer], depth[nearer] = i, here[nearer]
    return owner, left, top


def picture(sprite, left, top, size):
    out = np.zeros(size, int)
    h, w = sprite.pixels.shape
    y, x = sprite.y - top, sprite.x - left
    out[y:y + h, x:x + w] = np.where(sprite.mask, sprite.pixels, 0)
    return out


def seen_from(n):
    """The same normal as the rotation that looks at it most directly sees it."""
    return max(((n[0], n[1], n[2]), (n[1], -n[0], n[2]), (-n[0], -n[1], n[2]), (-n[1], n[0], n[2])),
               key=lambda v: round(np.dot(v, CAMERA), 4))


def misfit(faces, sprite_at):
    owner, left, top = outline(faces)
    sprite = sprite_at(left, top, owner.shape)
    ours, game = owner >= 0, sprite > 0
    grown = lambda m: m | np.roll(m, 1, 0) | np.roll(m, -1, 0) | np.roll(m, 1, 1) | np.roll(m, -1, 1)
    missing = (game & ~grown(ours)).sum() / max(game.sum(), 1)
    extra = (ours & ~grown(game)).sum() / max(ours.sum(), 1)
    return missing, extra, (ours ^ game).sum(), owner, sprite, left, top


def slide(faces, aside, up):
    return [f + np.array([-aside / 2, aside / 2, up]) for f in faces]


def placed(images):
    """Every model where it fits its picture best."""
    for family, numbers, faces, *how in wooden():
        yield 0, family, numbers, faces, how
    offsets = {}
    for family, numbers, faces, *how in metal():
        n = numbers[0]
        at = lambda *where: picture(images.sprite(n), *where)
        lengths = family in dict((k[0], 1) for k in POLES) or family in ('thick', 'truss')
        # Every length of a pole stands on the same spot as its longest one.
        if lengths:
            first = max(f for f in (3124, 3141, 3158, 3175, 3192, 3209, 3226, 3262, 3317, 3353, 3658) if f <= n)
            if first not in offsets:
                tall = [m for m in metal() if m[1][0] == first + LENGTHS - 1][0][2]
                tall_at = lambda *where: picture(images.sprite(first + LENGTHS - 1), *where)
                offsets[first] = min(((misfit(slide(tall, a, u), tall_at)[2], abs(a) + abs(u), a, u)
                                      for a in range(-4, 5) for u in range(-5, 6)))[2:]
            offset = offsets[first]
        elif family in ('footing', 'legs'):
            offset = 0, 0
        else:
            offset = min(((misfit(slide(faces, a, u), at)[2], abs(a) + abs(u), a, u) for a in range(-4, 5) for u in range(-5, 9)))[2:]
        yield 1, family, numbers, slide(faces, *offset), how


def common_pixel(sprites, shade):
    """The spot, from the pictures' origin, whose colour is nearest to SHADE in all of them."""
    left, top, size = -40, -100, (160, 90)
    cost = np.zeros(size)
    for s in sprites:
        p = picture(s, left, top, size)
        cost += np.where(p == 0, 1000, np.where(p == shade, 0, 1 + np.minimum(abs(p - shade), 50)))
    y, x = np.unravel_index(cost.argmin(), size)
    return x + left + .5, y + top + .5


def main():
    images = rct2.load_g1(str(ROOT / 'originals/g1.dat'))
    table = defaultdict(lambda: defaultdict(Counter))
    built = []
    for pole_, family, numbers, faces, how in placed(images):
        missing, extra, _, owner, sprite, left, top = misfit(faces, lambda *where: picture(images.sprite(numbers[0]), *where))
        votes = defaultdict(Counter)
        both = (owner >= 0) & (sprite > 0)
        for i, colour in zip(owner[both], sprite[both]):
            votes[i][int(colour)] += 1
            table[family][tuple(np.round(normal(faces[i]), 1) + 0.)][int(colour)] += 1
        built.append((family, numbers, faces, owner, sprite, votes, how, pole_))
        print(f'{numbers[0]} {family} faces {len(faces)} missing {missing:.1%} too much {extra:.1%}')
    lines, colours = [], {}
    for family, numbers, faces, owner, sprite, votes, how, pole_ in built:
        known = {n: c for n, c in table[family].items() if sum(c.values()) >= 6} or table[family]
        sprites = [images.sprite(n) for n in numbers]
        lines.append('faces')
        chosen, spots = [], {}
        for i, f in enumerate(faces):
            corners = ' '.join(f'{v:.4g}' for v in f.reshape(-1))
            if sum(votes[i].values()) >= 8:
                shade = votes[i].most_common(1)[0][0]
            else:
                n = seen_from(normal(f))
                near = min(known, key=lambda k: np.sum((np.array(k) - n) ** 2))
                shade = known[near].most_common(1)[0][0]
            if family == 'footing' and np.abs(f[:, :2]).max() > 4:
                shade = Counter(sprite[(sprite > 0) & (sprite < MAIN_COLOUR)].tolist()).most_common(1)[0][0]
            chosen.append(shade)
            if how and i < len(how[0]):
                lines.append(f'{how[0][i]} {corners}')
                continue
            if shade not in spots:
                spots[shade] = common_pixel(sprites, shade)
            lines.append('sp %g %g %s' % (*spots[shade], corners))
        colours[numbers[0]] = chosen
        lines += [f'picture g{n} 0 {pole_}' for n in numbers]
    out = ROOT / 'shapes/track/supports.txt'
    out.write_text('\n'.join(lines) + '\n')
    print(f'{len(built)} models, {out.stat().st_size / 1000:.0f} kB')
    if len(sys.argv) > 1:
        sheet(sys.argv[1], [int(a) for a in sys.argv[2:]], built, colours)


def sheet(out, wanted, built, colours):
    from PIL import Image
    grey = np.zeros((256, 3), np.uint8)
    grey[:] = (90, 60, 60)
    for i in range(12):
        grey[243 + i] = 60 + 17 * i
    grey[0] = (70, 80, 110)
    strip = []
    for family, numbers, faces, owner, sprite, *_ in built:
        if wanted and numbers[0] not in wanted:
            continue
        shades = np.array(colours[numbers[0]] + [0])
        both = np.concatenate([grey[sprite], grey[shades[owner]]])
        strip.append(both)
    columns = min(len(strip), 12)
    while len(strip) % columns:
        strip.append(np.zeros_like(strip[0]))
    rows = [np.concatenate(strip[i:i + columns], 1) for i in range(0, len(strip), columns)]
    picture_ = Image.fromarray(np.concatenate(rows))
    picture_.resize((picture_.width * 2, picture_.height * 2), 0).save(out)


if __name__ == '__main__':
    main()
