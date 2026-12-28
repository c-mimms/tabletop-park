"""Roofs over station platforms, shared by the station styles."""
from shapekit import Parts


def sheets(outline, thick, end=16):
    """Boards along the track, so that the inside has its own pixels. OUTLINE is a list of (y, z) from one side of the
    platform to the other."""
    parts = Parts()
    for (y0, z0), (y1, z1) in zip(outline, outline[1:]):
        parts.hull([(x, y, z - d) for x in (-end, end) for y, z in ((y0, z0), (y1, z1)) for d in (0, thick)], cut=True)
    return parts


def wall(y, top, thick, end):
    """In two halves: the game's picture of the far wall leaves out the half that the near one hides, so that each half
    has only one view that shows its inside. The outside comes from one view, for the same light on both halves."""
    inner = y - thick if y > 0 else y + thick
    parts = Parts()
    for x in ((-end, 0), (0, end)):
        parts.box(*x, min(y, inner), max(y, inner), 0, top, cut=True)
        parts.parts[-1].views = (2, 1 if x[0] else 0) if y < 0 else (0, 2 if x[0] else 3)
    return parts


def covers(shape, *profile, side=16, thick=1, end=16, first=17, rise=8, glass=None):
    """PROFILE is the roof as (y, z) from the eave to the ridge. The walls stand at SIDE, THICK inwards, and reach to END along the track. A tall roof is
    the same one RISE higher. FIRST is the number of the style's first roof picture."""
    for start in filter(None, (first, glass)):
        for tall in (0, 1):
            roof = [(y, z + tall * rise) for y, z in profile]
            whole = roof + [(-y, z) for y, z in roof[::-1] if y]
            boards = sheets(whole, .8)
            walls = {way: wall(way * side, roof[0][1], thick, end) for way in (1, -1)}
            for view in range(4):
                front = 1 if view < 2 else -1
                image = start + tall * 6 + view % 2 * 3
                near = Parts()
                near.parts = boards.parts + walls[front].parts
                for back in (image, image + 1):
                    shape.picture(f'o{back}', view, walls[-front])
                shape.picture(f'o{image + 2}', view, near)
    return shape
