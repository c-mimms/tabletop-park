"""Compile one shape and draw it beside the game's own pictures. Usage: python3 tools/shape.py NAME [FRAME]

Writes the file that the park uses, and out/shapes/NAME.png (NAME.FRAME.png if you name a frame):
  row 1: the game's four pictures     row 2: ours from the same four angles     row 3: where they differ, in red
  row 4: ours halfway between those angles     row 5: ours from lower down     row 6: ours from high up"""
import os
import runpy
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import binary_dilation

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import raster
import shapekit
from shapekit import ROOT, TRUE

ZOOM = 2
LAWN = (104, 128, 84)


def camera(turn, elevation):
    """turn 0 to 4 in quarter turns. 30 degrees up is the game's own height."""
    a, e = np.radians(turn * 90 + 45), np.radians(elevation)
    right = np.array([-np.sin(a), np.cos(a), 0])
    toward = np.array([np.cos(a) * np.cos(e), np.sin(a) * np.cos(e), np.sin(e)])
    down = -np.cross(toward, right)
    return np.array([right, down, toward]) * TRUE * 2 ** .5


def triangles(shape, frame, cam):
    """Every face of one frame: corners, pixel positions, and which sprite it uses."""
    out = {}
    for r, drawn in enumerate(frame['views']):
        view, order = r + shape.data['direction'] & 3, 0
        for image, x, y, sequence, colours, _ in drawn:
            made = shape.faces.get(f'{image}/{view}')
            if made is None or made[2] != sequence:
                continue
            order += 1
            sx, sy, pixels = shape.sprites[image]
            moved = shapekit.slide(made[3], (x, y), view) if f'{image}/{view}' in shape.moving else 0
            for kind, source, p in made[4]:
                p = p + moved
                if kind == 'b':
                    turn = np.arctan2(cam[2][1], cam[2][0])
                    if np.cos(turn - np.radians(45 + 90 * view)) < np.cos(np.radians(45)) - 1e-9:
                        continue
                    h, w = pixels.shape
                    uv = np.array([(0, h), (w, h), (w, 0), (0, 0)], float)
                    s = uv + [x + sx, y + sy] - (0 if source is None else source[1])
                    ax, ay, _ = shapekit.quarter(p[0], view)
                    side = (s[:, 0] - (ay - ax)) * 2 ** -.5
                    z = (ax + ay) / 2 - s[:, 1]
                    a = turn
                    p = np.stack([p[0][0] - side * np.sin(a), p[0][1] + side * np.cos(a), z], 1)
                elif source is not None and source[0] == 'pixel':
                    uv = np.tile(source[1] - np.add(made[3], (sx, sy)), (len(p), 1))
                else:
                    uv = shapekit.on_screen(p, view) - [x + sx, y + sy] + (0 if source is None else source[1])
                for i in range(1, len(p) - 1):
                    out.setdefault((image, colours, kind, order), []).append((p[[0, i, i + 1]], uv[[0, i, i + 1]]))
    return out


def draw(shape, frame, turn, elevation, size, origin, zoom=1):
    cam = camera(turn, elevation)
    best = np.full((size[1], size[0]), -np.inf)
    colour = np.zeros((size[1], size[0]), int)
    for (image, colours, kind, order), items in triangles(shape, frame, cam).items():
        tri, uv = np.array([i[0] for i in items]), np.array([i[1] for i in items])
        flat = tri @ cam.T
        a, b = flat[:, 1, :2] - flat[:, 0, :2], flat[:, 2, :2] - flat[:, 0, :2]
        front = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0] < 0
        if kind != 'b':
            tri, uv = tri[front], uv[front]
        if not len(tri):
            continue
        face, bary, depth = raster.render(tri, cam, size, origin, zoom)
        pixels = shape.sprites[image][2]
        if kind == 's':
            pixels = shapekit.filled(pixels)
        h, w = pixels.shape
        at = np.floor((uv[face] * bary[..., None]).sum(-2) + 1e-6).astype(int)
        inside = (at[..., 0] >= 0) & (at[..., 0] < w) & (at[..., 1] >= 0) & (at[..., 1] < h)
        value = pixels[np.clip(at[..., 1], 0, h - 1), np.clip(at[..., 0], 0, w - 1)]
        value = np.where(inside | (kind == 's'), value, 0)
        depth = depth + order * .05
        ok = (face >= 0) & (value > 0) & (depth > best)
        best[ok] = depth[ok]
        colour[ok] = shape.colours[colours][value[ok]]
    return colour


def original(shape, frame, view, size, origin):
    out = np.zeros((size[1], size[0]), int)
    for image, x, y, sequence, colours, _ in frame['views'][view - shape.data['direction'] & 3]:
        made = shape.faces.get(f'{image}/{view}')
        if made is None or made[2] != sequence:
            continue
        sx, sy, pixels = shape.sprites[image]
        yy, xx = np.nonzero(pixels)
        out[yy + y + sy + origin[1], xx + x + sx + origin[0]] = shape.colours[colours][pixels[yy, xx]]
    return out


def canvas(shape, frame):
    reach = [30]
    for image, view, _, (x, y), _ in shape.faces.values():
        sx, sy, pixels = shape.sprites[image]
        h, w = pixels.shape
        reach += [-(x + sx), x + sx + w]
    half = int(max(reach) * 1.2) + 14
    top = max(-(y + shape.sprites[i][1]) for i, _, _, (_, y), _ in shape.faces.values()) + 14
    low = max(y + shape.sprites[i][1] + shape.sprites[i][2].shape[0] for i, _, _, (_, y), _ in shape.faces.values()) + 14
    return (2 * half, int(max(top, 20) + max(low, half * .6))), (half, int(max(top, 20)))


def coloured(shape, indices):
    picture = shape.palette[indices]
    picture[indices == 0] = LAWN
    return picture


def main():
    name = sys.argv[1]
    shape = runpy.run_path(f'{ROOT}/shapes/{name}.py')['shape'].compile()
    frames = shape.data['frames']
    chosen = int(sys.argv[2]) if len(sys.argv) > 2 else len(frames) // 3
    size, origin = canvas(shape, frames[0])
    scores = []
    for n in sorted({0, chosen, *range(0, len(frames), max(1, len(frames) // 8))}):
        for v in range(4):
            game, ours = original(shape, frames[n], v, size, origin), draw(shape, frames[n], v, 30, size, origin)
            both, either = (game > 0) & (ours > 0), (game > 0) | (ours > 0)
            far = ((game > 0) & ~binary_dilation(ours > 0, np.ones((3, 3)))) | ((ours > 0) & ~binary_dilation(game > 0, np.ones((3, 3))))
            scores.append((n, v, both.sum() / max(either.sum(), 1), 1 - far.sum() / max(either.sum(), 1)))
    frame, rows = frames[chosen], [[], [], [], [], [], []]
    big = (size[0] * ZOOM, size[1] * ZOOM)
    middle = (origin[0] * ZOOM, origin[1] * ZOOM)
    grow = lambda p: np.repeat(np.repeat(p, ZOOM, 0), ZOOM, 1)
    for v in range(4):
        game, ours = original(shape, frame, v, size, origin), draw(shape, frame, v, 30, size, origin)
        rows[0].append(grow(coloured(shape, game)))
        rows[1].append(grow(coloured(shape, ours)))
        wrong = ((game > 0) != (ours > 0))[..., None]
        rows[2].append(grow(np.where(wrong, (255, 0, 0), coloured(shape, ours) // 2 + 60).astype(np.uint8)))
        for row, turn, up in ((3, v + .5, 30), (4, v + .25, 12), (5, v + .75, 60)):
            rows[row].append(coloured(shape, draw(shape, frame, turn, up, big, middle, ZOOM)))
    sheet = np.concatenate([np.concatenate(r, 1) for r in rows])
    os.makedirs(f'{ROOT}/out/shapes', exist_ok=True)
    picture = Image.fromarray(sheet.astype(np.uint8))
    pen = ImageDraw.Draw(picture)
    for i, words in enumerate(('game', 'ours, same angles', 'outline errors in red', 'ours, halfway', 'ours, low', 'ours, high')):
        pen.text((6, i * big[1] + 4), words, fill=(255, 255, 255))
    picture.save(f'{ROOT}/out/shapes/{name}{f".{chosen}" if len(sys.argv) > 2 else ""}.png')
    path = shape.write()
    placed, listed = shape.places(), set(shape.faces)
    faces = [len(f[4]) for f in shape.faces.values()]
    worst = min(scores, key=lambda s: s[3])
    print(f'outline match: mean {np.mean([s[2] for s in scores]):.1%} exact, {np.mean([s[3] for s in scores]):.1%} within one pixel;'
          f' worst {worst[3]:.1%} within one pixel (frame {worst[0]}, view {worst[1]})')
    print(f'{len(listed)} pictures have a shape, with at most {max(faces)} faces each. {os.path.getsize(path) / 1e6:.2f} MB')
    rest = sorted({k.split('/')[0] for k in placed if k not in listed}, key=lambda k: (k[0], int(k[1:])))
    print('without a shape:', ' '.join(rest[:40]) or 'none', '...' if len(rest) > 40 else '')


if __name__ == '__main__':
    main()
