"""Park entrances: three tiles, each with its own picture, that see and hide each other as one object.

The y axis runs along the gate. The left tower stands on the tile at y = -32, the right one on the tile at y = 32."""
import numpy as np

from shapekit import Shape, cut, on_screen, quarter, size

class Gate(Shape):
    """One Parts for the whole gate. Each piece goes to the picture that holds its pixels.

    seams: for each view, the screen lines ('x' or 'y', where) at which one picture stops and the next one goes on.
    side, above: what stands further out than side and lower than above is always part of a tower.
    outer: what stands further out than this is part of a tower at any height."""

    def __init__(self, name, parts, seams=((), (), (), ()), side=16.2, above=65, outer=99):
        super().__init__(name)
        self.seams, self.side, self.above, self.outer = seams, side, above, outer
        for view in range(4):
            for tile in range(3):
                self.picture(f'o{3 * view + tile}', view, parts)

    def compile(self):
        super().compile()
        for view in range(4):
            keys = [f'o{3 * view + tile}/{view}' for tile in range(3)]
            shared = {}
            for key in keys:
                for face in self.faces[key][4]:
                    shared.setdefault((face[0], str(face[1]), face[2].tobytes()), face)
            given = [[], [], []]
            for face in shared.values():
                for piece in split(face, view, self.seams[view]):
                    given[self.holder(piece, view, keys)].append(piece)
            for key, faces in zip(keys, given):
                self.faces[key] = (*self.faces[key][:4], faces)
        return self

    def holder(self, face, view, keys):
        _, source, points = face
        _, y, z = points.mean(0)
        if abs(y) > self.outer or abs(y) > self.side and z < self.above:
            return 1 if y < 0 else 2
        weights = np.random.default_rng(1).dirichlet(np.ones(len(points)), 60)
        at = on_screen(weights @ points, view)
        if source is not None:
            at = at + source[1] if source[0] == 'shift' else np.asarray(source[1])[None]
        return int(np.argmax([self.filled(key, at) + (key is keys[0]) * .01 for key in keys]))

    def filled(self, key, at):
        image, _, _, _, _ = self.faces[key]
        left, top, pixels = self.sprites[image]
        x, y = np.floor(at - np.array([left, top]) - self.faces[key][3]).astype(int).T
        inside = (x >= 0) & (y >= 0) & (x < pixels.shape[1]) & (y < pixels.shape[0])
        return (pixels[y[inside], x[inside]] > 0).sum() / len(at)


def split(face, view, seams):
    kind, source, points = face
    pieces = [points]
    if kind != 'b' and (source is None or source[0] == 'shift'):
        for axis, where in seams:
            normal = quarter({'x': (-1, 1, 0), 'y': (.5, .5, -1)}[axis], -view & 3).astype(float)
            offset = where - (source[1]['xy'.index(axis)] if source else 0)
            pieces = [p for piece in pieces for p in cut(piece, normal, offset) if p is not None and size(p) > .02]
    return [(kind, source, p) for p in pieces]


def ball(centre, r, sides=6):
    a = np.arange(sides) * 2 * np.pi / sides
    x, y, z = centre
    points = [(x + r * c * np.cos(t), y + r * c * np.sin(t), z + r * s / .8165) for c, s in ((.8, -.6), (.8, .6)) for t in a]
    return points + [(x, y, z - r / .8165), (x, y, z + r / .8165)]


def limb(parts, a, ra, b, rb):
    """A rounded piece of a statue from one ball to another."""
    return parts.hull(ball(a, ra) + ball(b, rb))
