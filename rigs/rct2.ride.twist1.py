"""Twist: a middle post, three lattice arms that turn about it, and three tubs under each arm that turn the other way."""
import sys

import numpy as np

sys.path[:0] = ['tools']
from rigkit import Place, Rig, around

ARM_START, ARM_STEP, TUB_START, TUB_STEP = 30.1, -5, 285, 10 / 3
ARM, REACH = 27, 14
GREEN, ORANGE, SEAT = 243, 202, 10
BLOCK = .8

rig = Rig('rct2.ride.twist1', 3, 24, (0, -23))
post = rig.part(Place())
arm = rig.part(*[Place(second=(ARM_START - 120 * k, ARM_STEP, 0)) for k in range(3)])
tub = rig.part(*[Place((ARM_START - 120 * k, ARM_STEP, ARM), (TUB_START + 24 * k * TUB_STEP + 120 * n, TUB_STEP, REACH))
                 for k in range(3) for n in range(3)])


def plain(colour, width=4, height=4):
    return np.full((height, width), colour)


def spans(corners):
    a, b, _, d = [np.array(c, float) for c in corners]
    return np.linalg.norm(b - a), np.linalg.norm(d - a)


def upright(a, b, z0, z1):
    return [(*a, z1), (*b, z1), (*b, z0), (*a, z0)]


def column(part, centre, radius, z0, z1, sides, colour, top=None):
    ring = [np.array(centre) + radius * around((i + .5) * 360 / sides) for i in range(sides)]
    for i in range(sides):
        a, b = ring[i], ring[(i + 1) % sides]
        out = (a + b) / 2 - centre
        side = upright(a, b, z0, z1)
        pixels = plain(colour, 3, max(2, int(z1 - z0)))
        pixels[-1], pixels[0] = colour - 1, colour + 1
        rig.face(part, side, rig.painted(pixels, (*(out / np.linalg.norm(out)), 0), spans(side)))
    cap = rig.painted(plain(top or colour), (0, 0, 1), (2 * radius, 2 * radius))
    rig.face(part, [(*p, z1) for p in ring[::-1]], cap,
             whole=[tuple((p - centre) / radius / 2 + .5) for p in ring[::-1]])


def bar(cells, a, b, colour, thick=1):
    """A bar of blocks between two points."""
    a, b = np.array(a, float) / BLOCK, np.array(b, float) / BLOCK
    steps = int(np.ceil(abs(b - a).max())) * 2
    for n in range(steps + 1):
        x, y, z = np.floor(a + (b - a) * n / steps).astype(int)
        for up in range(thick):
            cells.setdefault((int(x), int(y), int(z) - up), colour)


column(post, (0, 0), 5, 5, 14, 6, GREEN + 3)
column(post, (0, 0), 4, 14, 38, 8, GREEN + 2, GREEN + 2)

WIDE, NARROW, INNER, OUTER = 7.5, 2.2, 3.5, ARM - 1.5
LOW, HIGH, TIP_LOW, TIP_HIGH = 25, 31, 27, 30.5
truss = {}
near, far = [np.array((INNER, s * WIDE)) for s in (-1, 1)], [np.array((OUTER, s * NARROW)) for s in (-1, 1)]
BAYS = 4


def rail(side, t, high):
    ground = near[side] + (far[side] - near[side]) * t
    ends = (HIGH, TIP_HIGH) if high else (LOW, TIP_LOW)
    return (*ground, ends[0] + (ends[1] - ends[0]) * t)


for side in (0, 1):
    bar(truss, rail(side, 0, True), rail(side, 1, True), ORANGE + 4)
    bar(truss, rail(side, 0, False), rail(side, 1, False), ORANGE + 1)
for n in range(BAYS):
    start, end = n / BAYS, (n + 1) / BAYS
    bar(truss, rail(n % 2, start, True), rail(1 - n % 2, end, True), ORANGE + 2)
    if n % 2:
        for side in (0, 1):
            bar(truss, rail(side, start, True), rail(side, start, False), ORANGE + 1)
bar(truss, rail(0, 0, True), rail(1, 0, True), ORANGE + 3)
rig.blocks(arm, truss, BLOCK)
column(arm, (ARM, 0), 2.9, 26, 31, 6, ORANGE + 3, ORANGE + 4)
column(arm, (ARM, 0), 2.3, 5, 26, 6, GREEN + 3)

HALF, BACK, FRONT, SIDE = 6.2, -5, 5.5, -1.2


def mirrored(texture, clean):
    """One half of a symmetrical face is hidden behind the hub in most pictures. Copy the clean half over it."""
    for pixels in rig.textures[texture]:
        half = pixels.shape[1] // 2
        if clean == 'left':
            pixels[:, half:] = pixels[:, :half][:, ::-1]
        else:
            pixels[:, :half] = pixels[:, half:][:, ::-1]
    return texture


def flat(corners, pixels, **options):
    a, b, _, d = [np.array(c, float) for c in corners]
    normal = np.cross(d - a, b - a)
    rig.face(tub, corners, rig.painted(pixels, normal / np.linalg.norm(normal), spans(corners)), **options)


back = [(-HALF, BACK, 15), (HALF, BACK, 15), (HALF, BACK, 5), (-HALF, BACK, 5)]
rig.face(tub, back, mirrored(rig.taken(tub, back, (16, 10), (GREEN, ORANGE)), 'left'))
inner = [(HALF, BACK + 1, 15), (-HALF, BACK + 1, 15), (-HALF, BACK + 1, 7), (HALF, BACK + 1, 7)]
rig.face(tub, inner, mirrored(rig.taken(tub, inner, (16, 8), (GREEN, SEAT)), 'right'))
flat([(-HALF, BACK + 1, 15), (HALF, BACK + 1, 15), (HALF, BACK, 15), (-HALF, BACK, 15)], plain(GREEN + 3, 8, 2))

end = [(HALF, BACK, 14), (HALF, SIDE, 14), (HALF, SIDE, 5), (HALF, BACK, 5)]
panel = rig.taken(tub, end, (5, 9), (GREEN, ORANGE))
rig.face(tub, end, panel)
rig.face(tub, [(-x, y, z) for x, y, z in end][::-1], panel, whole=[(0, 1), (1, 1), (1, 0), (0, 0)])
sill = plain(GREEN + 3, 8, 4)
sill[0], sill[-1] = GREEN + 5, GREEN + 1
for x in (HALF, -HALF):
    corners = [(x, SIDE, 9), (x, FRONT, 9), (x, FRONT, 5), (x, SIDE, 5)]
    flat(corners if x > 0 else [corners[1], corners[0], corners[3], corners[2]], sill)
    inside = [(x * .92, BACK + 1, 14), (x * .92, SIDE, 14), (x * .92, SIDE, 7), (x * .92, BACK + 1, 7)]
    flat(inside if x < 0 else [inside[1], inside[0], inside[3], inside[2]], plain(SEAT + 1))
    low = [(x * .92, SIDE, 9), (x * .92, FRONT, 9), (x * .92, FRONT, 6), (x * .92, SIDE, 6)]
    flat(low if x < 0 else [low[1], low[0], low[3], low[2]], plain(GREEN + 2))

front = plain(GREEN + 2, 16, 5)
front[0], front[2:4, 1:-1], front[-1] = GREEN + 4, ORANGE + 2, GREEN + 1
flat([(HALF, FRONT, 9), (-HALF, FRONT, 9), (-HALF, FRONT, 4), (HALF, FRONT, 4)], front)
flat([(-HALF, FRONT - 1, 9), (HALF, FRONT - 1, 9), (HALF, FRONT - 1, 6), (-HALF, FRONT - 1, 6)], plain(GREEN + 1))
flat([(-HALF, FRONT, 9), (HALF, FRONT, 9), (HALF, FRONT - 1, 9), (-HALF, FRONT - 1, 9)], plain(GREEN + 2, 8, 2))
flat([(-HALF, SIDE + 1, 9), (HALF, SIDE + 1, 9), (HALF, BACK + 1, 9), (-HALF, BACK + 1, 9)], plain(SEAT, 8, 4))
flat([(HALF, SIDE + 1, 9), (-HALF, SIDE + 1, 9), (-HALF, SIDE + 1, 6), (HALF, SIDE + 1, 6)], plain(SEAT))
flat([(-HALF, FRONT - 1, 6), (HALF, FRONT - 1, 6), (HALF, SIDE + 1, 6), (-HALF, SIDE + 1, 6)], plain(GREEN, 8, 4))
flat([(-HALF, BACK, 5), (HALF, BACK, 5), (HALF, FRONT, 5), (-HALF, FRONT, 5)], plain(GREEN))
struts = {}
bar(struts, (-REACH + 2, 0, 6), (-HALF, 0, 6), GREEN + 2, 2)
bar(struts, (-REACH + 1.5, 0, 22), (-HALF, -3, 14), GREEN + 2, 2)
rig.blocks(tub, struts, BLOCK)

rig.save()
