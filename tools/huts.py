"""Ride entrances and exits. A station style has one hut of each, and every ride uses them."""
from shapekit import Part, Parts, Shape


def huts(name, entrance, way_out, sign, door, recess=1.5, behind=None, windows=None):
    """The pictures of one station style.

    entrance, way_out: the outsides. Give walls with doors or windows cut=True. The doors are in the +x and -x walls.
    sign: only the board that the scrolling text runs over, a little larger than in the entrance.
    door: (x, y, jamb, z). x and y are half the length and width of the walls. The game draws the far pillar of each
    door wall, from y to jamb and up to z, in the back picture together with what is seen through the door.
    recess: how far behind the door wall the picture of the inside stands.
    behind: more of the entrance that a back picture shows, for example a corner of the roof. Use cut=True.
    windows: (x, y, low, high), a sheet just inside each side wall, for what the game shows through windows or columns.
    x is half its length, y its distance from the middle. Without it the lawn shows through."""
    shape = Shape(name)
    x, y, jamb, z = door
    back = Parts()
    for way in (1, -1):
        def block(x0, x1, y0, y1, top, kind):
            points = [(way * a, way * b, c) for a in (x0, x1) for b in (y0, y1) for c in (0, top)]
            part = Part(points, kind)
            part.facets = [f for f in part.facets if f[0][0] * way > .9]
            back.parts.append(part)
        block(x - .3, x - .05, -y, -jamb, z + 8, 'c')
        block(x - recess - .3, x - recess, -y + 2, y - 2, z, 's')
        if windows:
            half, side, low, high = windows
            back.panel([(a, way * side, c) for a, c in ((-half, low), (half, low), (half, high), (-half, high))], cut=False)
            back.parts[-1].facets = [f for f in back.parts[-1].facets if f[0][1] * way > .9]
    both = Parts()
    both.parts = back.parts + (behind.parts if behind else [])
    for first, inside, outside in ((1, both, entrance), (9, back, way_out)):
        shape.views([f'o{first + v}' for v in range(4)], inside)
        shape.views([f'o{first + 4 + v}' for v in range(4)], outside)
    shape.views(['sign'] * 4, sign, overlay=True)
    return shape
