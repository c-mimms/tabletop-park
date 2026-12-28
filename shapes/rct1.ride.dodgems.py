"""The dodgems hall: an open-sided roof of two ridges. Its posts and fences are in the fence pictures.

Each roof picture is painted on eight of the sixteen tiles, but the engine draws the shape of a picture on one tile
only. So the faces of one tile are repeated here over all eight, with the same pixels."""
import numpy as np

import shapekit
from shapekit import Shape, on_screen

EAVE, RIDGE, OVER = 32, 42.5, .6
PICTURES = (((21928, 21929, 21926, 21927), 0), ((21926, 21927, 21928, 21929), 32))


def ccw(points, toward):
    p = np.array(points, float)
    normal = sum(np.cross(p[i] - p[0], p[i + 1] - p[0]) for i in range(1, len(p) - 1))
    return p if normal @ toward > 0 else p[::-1]


def pieces(left):
    """The faces of one tile and the view that paints each. left is 0 where the roof rises along x, 32 where it falls."""
    rises = left == 0
    low, high = (left - 16, left + 16) if rises else (left + 16, left - 16)
    near, far = ((1, 2), (0, 3)) if rises else ((0, 3), (1, 2))
    step = OVER if rises else -OVER
    tilt = OVER * (RIDGE - EAVE) / 32
    (x0, z0), (x1, z1) = (low - step, EAVE - tilt), (high + step, RIDGE + tilt)

    def strip(a, b):
        return [(x0, a, z0), (x1, a, z1), (x1, b, z1), (x0, b, z0)]

    for view, way in zip(near, (1, -1)):
        yield view, strip(0, way * (16 + OVER)), (0, 0, 1), False
        yield view, strip(0, way * 8), (0, 0, 1), True
    for view, way in zip(far, (1, -1)):
        yield view, strip(way * 8, way * 16), (0, 0, 1), True
        y = way * 15.9
        truss = [(x0, y, EAVE - 3), (x1, y, EAVE - 6), (x1, y, RIDGE), (x0, y, EAVE + 1)]
        yield view, truss, (0, way, 0), False


class Hall(Shape):
    def compile(self):
        places, self.faces = self.places(), {}
        for images, left in PICTURES:
            for view, corners, toward, glass in pieces(left):
                number = images[view] + (4 if glass else 0)
                key = f'g{number}/{view}'
                tiles = {s: np.array([32 * (s // 4), 32 * (s % 4), 0]) for s in places[key]}
                sequence = min(tiles, key=lambda s: (s // 4, s % 4))
                x, y = places[key][sequence]
                sx, sy, pixels = self.sprites[f'g{number}']
                home = tiles[sequence]
                local = ccw(corners, np.array(toward)) + (home[0] - left, home[1], 0)
                face = shapekit.within(('c', None, local), view, (x + sx, y + sy), pixels.shape)
                if face is None:
                    continue
                faces = self.faces.setdefault(key, (f'g{number}', view, sequence, (x, y), []))[4]
                for tile in tiles.values():
                    delta = tile - home
                    source = None if not delta.any() else ('shift', -on_screen(delta, view))
                    moved = face[2] + delta
                    faces += [('c', source, moved), ('c', source, moved[::-1])]
        return self


shape = Hall('rct1.ride.dodgems')
