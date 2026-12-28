"""Launched freefall: one length of the lattice mast, repeated up the tower, and the frame on the last one.

The car turns with the viewer. The game draws its far and near halves as two pictures, then each pair of riders."""
from shapekit import Parts, Shape

SIDE, CORE = 8.3, 4
WIDE, CUT, TOP = 12.8, 6.3, 38

mast = Parts().ring(0, 0, CORE, CORE, 0, 32.05, 12)
for a, b in ((-SIDE, -SIDE + .4), (SIDE - .4, SIDE)):
    mast.box(a, b, -SIDE, SIDE, 0, 34, cut=True).box(-SIDE, SIDE, a, b, 0, 34, cut=True)
frame = Parts()
for x in (-SIDE, SIDE):
    for y in (-SIDE, SIDE):
        frame.bar((x, y, 34), (0, 0, 47), 2, cut=True)

shape = Shape('rct2.ride.ssc1')
shape.views(['g14564'] * 4, mast)
shape.views(['g14565'] * 4, mast)
shape.views(['g14566'] * 4, frame)


def turned(x, y, quarters):
    for _ in range(quarters % 4):
        x, y = y, -x
    return x, y


def car(view):
    parts = Parts(only=view)
    outline = [turned(x, y, q) for q in range(4) for x, y in ((-CUT, WIDE), (CUT, WIDE))]
    for (x0, y0), (x1, y1) in zip(outline, outline[1:] + outline[:1]):
        parts.panel([(x0, y0, -.7), (x1, y1, -.7), (x1, y1, TOP), (x0, y0, TOP)])
    for q in range(4):
        corners = [(CUT, WIDE, TOP), (-CUT, WIDE, TOP), (-CUT, 20.7, 48), (CUT, 20.7, 48)]
        parts.panel([(*turned(x, y, q), z) for x, y, z in corners])
        seat = [(x, y, z) for x in (-CUT, CUT) for y in (WIDE + .1, 20) for z in (2, 15)]
        parts.hull([(*turned(x, y, q), z) for x, y, z in seat], cut=True)
    return parts


def riders(view, side, nearer):
    """A sheet that faces the viewer: SIDE -1 is left of the mast, NEARER is x + y."""
    corners = [((nearer - a) / 2, (nearer + a) / 2) for a in (side * 7, side * 32)]
    (x0, y0), (x1, y1) = (turned(x, y, -view) for x, y in corners)
    return Parts(only=view).panel([(x0, y0, -6), (x1, y1, -6), (x1, y1, 32), (x0, y0, 32)])


for view in range(4):
    far, near = car(view), car(view)
    for image in range(4, 12):
        shape.picture(f'o{image}', view, far if image % 2 else near)
    for first, side, nearer in ((12, 1, -17), (15, 1, 23), (18, -1, 23), (21, -1, -17)):
        for image in (first, first + 2):
            shape.picture(f'o{image}', view, riders(view, side, nearer), overlay=True)
