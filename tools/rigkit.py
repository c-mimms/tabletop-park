"""Models with textures of their own, for objects whose parts move.

A rig is a few rigid parts, each standing in one or more places that turn with the picture number. A texture holds
palette indices, so the game's colours still apply. One texel is about one pixel of the game, and faces painted by hand
get their grain from the original sprites. Each is stored twice: `plain` with the light taken out, for the
engine to light, and `drawn` with the light of the original sprite left in."""
import os

import numpy as np
from shapekit import ROOT, Shape, on_screen

SUN_AROUND, SUN_UP, SUN_STEPS = 140, 40, 5
GRAIN = 4


def around(degrees):
    angle = np.radians(degrees)
    return np.array([np.cos(angle), np.sin(angle)])


SUN = np.array([*(around(SUN_AROUND) * np.cos(np.radians(SUN_UP))), np.sin(np.radians(SUN_UP))])


SUN_LINE = 'sun ' + ' '.join(f'{n:.4f}' for n in SUN) + f' {SUN_STEPS}'


def written(name, lines):
    """Save a rig. Its textures are saved as places in the object's own pictures, so the file holds none of the game's art."""
    sprites = {k: pixels for k, (_, _, pixels) in Shape(name).sprites.items() if k[0] == 'o'}
    painted = [line.split() for line in lines if line.startswith('texture')]
    texels = [bytes.fromhex(words[k]) for words in painted for k in (3, 4)]
    needed, chosen = set(b''.join(texels)), []
    has = {k: set(pixels.ravel().tolist()) for k, pixels in sprites.items()}
    while best := max(has, key=lambda k: (len(has[k] & needed), -sprites[k].size)):
        if not has[best] & needed:
            break
        chosen.append(best)
        needed -= has[best]
    pool = np.concatenate([sprites[k].ravel() for k in chosen]).astype(int)
    spots = {v: np.nonzero(pool == v)[0] for v in np.unique(pool)}
    out, places = [], iter([places_of(t, pool, spots) for t in texels])
    for line in lines:
        words = line.split()
        if words[0] == 'texture':
            words[3:5] = next(places), next(places)
            line = ' '.join(words)
        out.append(line)
    out.insert(0, 'from ' + ' '.join(chosen))
    out.append(f'check {check_of(texels)}')
    folder = f'{ROOT}/out/home/rigs'
    os.makedirs(folder, exist_ok=True)
    with open(f'{folder}/{name}.txt', 'w') as file:
        file.write('\n'.join(out) + '\n')


def places_of(texels, pool, spots):
    """Runs of pixels: how far on from the last one, how many (x), and how many shades to add (s)."""
    runs, end = [], 0
    for value in texels:
        shift = 0
        if value not in spots:
            near = min(spots, key=lambda v: (abs(v - value), v))
            value, shift = near, value - near
        if runs and end < len(pool) and pool[end] == value and runs[-1][2] == shift:
            runs[-1][1] += 1
        else:
            places = spots[value]
            at = np.searchsorted(places, end)
            start = int(min(places[max(at - 1, 0):at + 1], key=lambda p: abs(p - end)))
            runs.append([start - end, 1, shift])
            end = start
        end += 1
    return ','.join(f'{jump}' + (f'x{count}' if count > 1 else '') + (f's{shift}' if shift else '') for jump, count, shift in runs)


def check_of(texels):
    total = 0
    for value in b''.join(texels):
        total = (total * 31 + value) % 2 ** 32
    return total


def pose_of(change):
    """The three rows of a rigid move: where x, y and z go, and how far it moves."""
    start = np.array(change(np.zeros(3)), float)
    return np.column_stack([np.array(change(e)) - start for e in np.eye(3)] + [start])


def light(normal):
    return int(round(SUN_STEPS * max(0, float(np.dot(normal, SUN)))))


def shaded(pixels, steps):
    """Lit by some steps. The darkest shades gain less, so that gaps and outlines stay dark."""
    pixels = np.asarray(pixels, int)
    start = np.where(pixels >= 243, 243, 10 + (pixels - 10) // 12 * 12)
    gain = (steps * np.minimum(pixels - start + 2, 5) + 2) // 5
    return np.where(pixels < 10, pixels, np.clip(pixels + gain, start, start + 11))


def unlit(pixels, steps):
    """The pixels that come nearest to these once they are lit."""
    every = np.arange(256)
    start = np.where(every >= 243, 243, 10 + (every - 10) // 12 * 12)
    lit = shaded(every, steps)
    miss = np.where((start[:, None] == start[None]) & (every >= 10), np.abs(lit[None] - every[:, None]) * 100 + every[None] - start[None], 10 ** 6)
    return np.where(np.arange(256) < 10, every, miss.argmin(1))[np.asarray(pixels, int)]


class Place:
    """turn: degrees at picture 0 and per picture. First `reach` along the first turn, then along the second."""

    def __init__(self, first=(0, 0, 0), second=(0, 0, 0)):
        self.first, self.second = first, second

    def pose(self, frame, point):
        a, da, reach = self.first
        b, db, further = self.second
        out = around(b + db * frame)
        side = np.array([-out[1], out[0]])
        flat = around(a + da * frame) * reach + out * (further + point[0]) + side * point[1]
        return np.array([*flat, point[2]])

    def turn(self, frame, normal):
        b, db, _ = self.second
        out = around(b + db * frame)
        return np.array([*(out * normal[0] + np.array([-out[1], out[0]]) * normal[1]), normal[2]])


class Part:
    def __init__(self, places):
        self.places, self.faces = places, []


class Rig:
    def __init__(self, name, first, count, place):
        self.name, self.first, self.count, self.origin = name, first, count, place
        self.sprites = Shape(name).sprites
        self.textures, self.parts = [], []
        self.random, self.patches, self.plains = np.random.default_rng(1), {}, {}

    def part(self, *places):
        self.parts.append(Part(places))
        return self.parts[-1]

    def texture(self, plain, drawn):
        self.textures.append((np.asarray(plain, np.uint8), np.asarray(drawn, np.uint8)))
        return len(self.textures) - 1

    def sample(self, place, frame, corners, size):
        x, y, pixels = self.sprites[f'o{self.first + frame}']
        a, b, _, d = [np.array(c, float) for c in corners]
        out = np.zeros(size[::-1], int)
        for row in range(size[1]):
            for column in range(size[0]):
                point = a + (b - a) * (column + .5) / size[0] + (d - a) * (row + .5) / size[1]
                u, v = on_screen(place.pose(frame, point), 0) - self.origin - (x, y)
                u, v = int(np.floor(u)), int(np.floor(v))
                if 0 <= v < pixels.shape[0] and 0 <= u < pixels.shape[1]:
                    out[row, column] = pixels[v, u]
        return out

    def taken(self, part, corners, size, allowed, votes=7):
        """The texture of a flat face, from the pictures that show it most nearly face on. CORNERS run from the top
        left. The most common pixel wins, so what stands in front in one picture drops out."""
        a, b, _, d = [np.array(c, float) for c in corners]
        normal = np.cross(d - a, b - a)
        normal /= np.linalg.norm(normal)
        seen = []
        for place in part.places:
            for frame in range(self.count):
                turned = place.turn(frame, normal)
                middle = place.pose(frame, (a + b + d + np.array(corners[2])) / 4)
                facing = turned @ np.array([1, 1, 2 ** .5 * .8]) / 2
                seen.append((round(facing, 1), middle[0] + middle[1], place, frame, light(turned)))
        seen.sort(key=lambda s: (-s[0], -s[1]))
        seen = seen[:votes]
        ramps = {k: i for i, r in enumerate(allowed) for k in range(r, r + 12)}
        tally = np.zeros((size[1], size[0], 256), int)
        first = None
        for rank, (_, _, place, frame, steps) in enumerate(seen):
            pixels = self.sample(place, frame, corners, size)
            known = np.isin(pixels, list(ramps))
            first = np.where(known, pixels, 0) if first is None else np.where((first == 0) & known, pixels, first)
            plain = unlit(pixels, steps)
            rows, columns = np.nonzero(known)
            tally[rows, columns, plain[rows, columns]] += 10
            tally[rows, columns, plain[rows, columns]] += votes - rank
        usual, flattest = tally.argmax(axis=2), unlit(first, seen[0][4])
        grainy = (flattest >= 10) & (abs(flattest - usual) <= 3)
        return self.texture(filled(np.where(grainy, flattest, usual)), filled(first))

    def grain(self, ramp):
        """Squares cut from the original pictures where they show this colour only, as steps from their middle shade."""
        if ramp not in self.patches:
            found = []
            for frame in range(self.count):
                pixels = self.sprites[f'o{self.first + frame}'][2].astype(int)
                for row in range(0, pixels.shape[0] - GRAIN, 2):
                    for column in range(0, pixels.shape[1] - GRAIN, 2):
                        square = pixels[row:row + GRAIN, column:column + GRAIN]
                        if ((square >= ramp) & (square < ramp + 12)).all():
                            found.append(np.clip(square - int(np.median(square)), -3, 3))
            self.patches[ramp] = found
        return self.patches[ramp]

    def grained(self, pixels):
        pixels = np.asarray(pixels, int)
        out = pixels.copy()
        for row in range(0, pixels.shape[0], GRAIN):
            for column in range(0, pixels.shape[1], GRAIN):
                here = pixels[row:row + GRAIN, column:column + GRAIN]
                for start in {243 if p >= 243 else 10 + (p - 10) // 12 * 12 for p in here.flat if p >= 10}:
                    patches = self.grain(int(start))
                    steps = patches[self.random.integers(len(patches))][:here.shape[0], :here.shape[1]]
                    mine = (here >= start) & (here < start + 12)
                    out[row:row + GRAIN, column:column + GRAIN][mine] = shaded(here, steps)[mine]
        return out

    def painted(self, pixels, normal=None, size=None):
        """A texture painted by hand, given without light. NORMAL is where it faces in the first picture.
        SIZE is the face's width and height in game units; the painting is stretched to it."""
        pixels = np.asarray(pixels, int)
        if size is not None:
            width, height = [max(1, int(round(n))) for n in size]
            rows, columns = [np.arange(n) * have // n for n, have in zip((height, width), pixels.shape)]
            pixels = pixels[rows][:, columns]
        pixels = self.grained(pixels)
        return self.texture(pixels, shaded(pixels, light(normal)) if normal is not None else pixels)

    def face(self, part, corners, texture, cut_out=False, both=False, whole=None):
        height, width = self.textures[texture][0].shape
        around_it = [(u * width, v * height) for u, v in whole] if whole else [(0, 0), (width, 0), (width, height), (0, height)]
        made = [(*c, *uv) for c, uv in zip(corners, around_it)][::-1]
        part.faces.append((texture, cut_out, made))
        if both:
            part.faces.append((texture, cut_out, made[::-1]))

    def blocks(self, part, cells, size):
        """Solid blocks SIZE wide, so that a slanted bar climbs in steps as it does in the original. CELLS maps
        (x, y, z) to a colour. Touching sides of one colour become one face."""
        for axis in range(3):
            for way in (1, -1):
                normal = np.eye(3)[axis] * way
                open_sides = {c for c in cells if tuple(np.add(c, normal).astype(int)) not in cells}
                along, across = [k for k in range(3) if k != axis]
                while open_sides:
                    start = min(open_sides)
                    runs = []
                    for k in (along, across):
                        step, run = np.eye(3, dtype=int)[k], [start]
                        while (n := tuple(int(v) for v in run[-1] + step)) in open_sides and cells[n] == cells[start]:
                            run.append(n)
                        runs.append((len(run), -k, run))
                    length, k, run = max(runs)
                    open_sides -= set(run)
                    self.strip(part, run, -k, normal, cells[start], size)

    def strip(self, part, run, along, normal, colour, size):
        up = np.eye(3)[along]
        side = np.cross(up, normal)
        middle = (np.array(run[0]) + run[-1] + 1) / 2 + normal / 2
        far, half = up * len(run) / 2, side / 2
        corners = [middle + far - half, middle + far + half, middle - far + half, middle - far - half]
        a, b, _, d = corners
        if np.dot(np.cross(d - a, b - a), normal) < 0:
            corners = [b, a, d, corners[2]]
        key = colour, tuple(normal)
        if key not in self.plains:
            self.plains[key] = self.texture([[colour]], shaded([[colour]], light(normal)))
        self.face(part, [c * size for c in corners], self.plains[key])

    def save(self):
        pictures = ' '.join(f'o{self.first + frame}' for frame in range(self.count))
        lines = [SUN_LINE]
        for plain, drawn in self.textures:
            lines.append(f'texture {plain.shape[1]} {plain.shape[0]} {plain.tobytes().hex()} {drawn.tobytes().hex()}')
        lines += ['piece 1', f'shows {pictures}', f'replaces {pictures}']
        for part in self.parts:
            lines.append('part')
            for place in part.places:
                poses = [pose_of(lambda p: place.pose(frame, p)) for frame in range(self.count)]
                lines.append('at ' + ' '.join(f'{n:.4f}' for pose in poses for n in pose.ravel()))
            for texture, cut_out, corners in part.faces:
                numbers = ' '.join(f'{n:.3f}' for c in corners for n in c)
                lines.append(f'face {texture} {"c" if cut_out else "s"} {len(corners)} {numbers}')
        written(self.name, lines)
        faces = sum(len(p.faces) * len(p.places) for p in self.parts)
        print(f'{self.name}: {len(self.textures)} textures, {faces} faces')


def filled(pixels):
    pixels = pixels.copy()
    while (pixels == 0).any() and pixels.any():
        grown = pixels.copy()
        for row, column in zip(*np.nonzero(pixels == 0)):
            near = pixels[max(row - 1, 0):row + 2, max(column - 1, 0):column + 2]
            if near.any():
                grown[row, column] = np.bincount(near[near > 0]).argmax()
        pixels = grown
    return pixels
