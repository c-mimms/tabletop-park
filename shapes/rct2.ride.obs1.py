"""Observation tower: one length of the mast, 32 units high, repeated up the tower, and the cap on the last one.

The cabin is round and turns with the viewer. The game draws its far and near halves as two pictures: odd and even."""
from shapekit import Parts, Shape

RED, STEEL = 6.1, 7.4

mast = Parts().ring(0, 0, RED, RED, 0, 32.05, 16)
cap = (Parts().ring(0, 0, STEEL, STEEL, 32, 54, 16)
       .tube(0, 0, STEEL, .6, 54, 63, 16, cut=True)
       .box(-.8, .8, -.8, .8, 54, 80))

shape = Shape('rct2.ride.obs1')
shape.views(['g14986'] * 4, mast)
shape.views(['g14987'] * 4, mast)
shape.views(['g14988'] * 4, cap)

for view in range(4):
    far, near = (Parts(only=view).lathe(0, 0, [(19, .5), (22, 18.5), (7.3, 27)], 20, cut=True) for _ in range(2))
    for image in range(11, 39):
        shape.picture(f'o{image}', view, far if image % 2 else near)
