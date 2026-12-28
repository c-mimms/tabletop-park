"""Rounded bodies for statues: a string of balls with the gaps between them filled."""
import numpy as np

BALL = [(np.cos(t) * np.cos(u), np.sin(t) * np.cos(u), np.sin(u))
        for u in (-np.pi / 4, 0, np.pi / 4) for t in np.arange(6) * np.pi / 3] + [(0, 0, -1), (0, 0, 1)]


def beads(parts, *balls, squeeze=1):
    """Each ball is (x, y, z, radius). squeeze makes the body narrower along y."""
    solids = [[(x + r * a, y + r * b * squeeze, z + r * c * 1.2247) for a, b, c in BALL] for x, y, z, r in balls]
    for a, b in zip(solids, solids[1:]):
        parts.hull(a + b)
