"""Find how a rigid object is turned and moved in each frame of its animation.

Usage: python3 tools/fitposes.py NAME IMAGE FRAME-FRAME...

The shape file must have a list POSES and a function ride(pose) that gives the Parts for one pose: degrees round x, y
and z, then x, y, z. IMAGE is the first picture; each frame has one picture per view. Each run of frames is followed
from its first frame, which starts from no turn at all, and the runs are fitted side by side. Prints the new POSES."""
import multiprocessing
import runpy
import sys

import numpy as np

import shapekit
from fitcar import Loose
from fitshape import Outlines
from shapekit import on_screen


def follow(name, first, low, high):
    judge = Outlines(name, 1)
    shapekit.Part = Loose
    ride = runpy.run_path(judge.path)['ride']

    def score(pose, frame):
        parts, right = ride(pose).parts, 0
        for view in range(4):
            grid, mask = judge.game([f'o{first + 4 * frame + view}'], view)
            ours = np.zeros_like(mask)
            for p in parts:
                grid.cover(ours, np.clip(on_screen(p.points, view), grid.low, grid.low + grid.size - 1))
            right += (ours & mask).sum() / (ours | mask).sum() / 4
        return right

    def fit(pose, frame):
        pose, best, steps = list(pose), score(pose, frame), np.array((4., 4., 4., 2., 2., 2.))
        while steps.max() > .2:
            for i in range(6):
                for way in (1, -1):
                    tried = list(pose)
                    tried[i] += way * steps[i]
                    now = score(tried, frame)
                    if now > best + 1e-6:
                        pose, best, steps[i] = tried, now, steps[i] * 1.3
                        break
                else:
                    steps[i] *= .5
        return pose, best

    out, pose, before = [], [0.] * 6, None
    for frame in range(low, high + 1):
        starts = [pose] if before is None else [pose, [2 * a - b for a, b in zip(pose, before)]]
        found, best = max((fit(s, frame) for s in starts), key=lambda f: f[1])
        before, pose = pose if out else None, found
        out.append((frame, tuple(round(float(n), 1) for n in found), best))
    return out


def main():
    name, first = sys.argv[1], int(sys.argv[2])
    runs = [tuple(map(int, r.split('-'))) for r in sys.argv[3:]]
    with multiprocessing.get_context('fork').Pool(min(len(runs), 8)) as pool:
        for found in pool.starmap(follow, [(name, first, *r) for r in runs]):
            for frame, pose, best in found:
                print(f'    {pose},  # {frame}: {best:.1%}')


if __name__ == '__main__':
    main()
