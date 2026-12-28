from carkit import Car
from shapekit import Shape

car = Car(Shape('rct1.ride.chairlift_cars'))
shape, body = car.shape, car.body
shape.swing = 0, 0, 'upright'
body.ring(0, 0, 5.6, 5.6, -10.8, -9.8, 12)
body.box(-.4, .4, -2.1, -1.4, -10, 1.6)
body.box(-.5, .5, -2.4, -.9, -9.8, -6)
body.box(-.4, .4, -2.1, .4, .8, 1.6)
body.box(-.4, .4, -.2, .4, 0, .8)
for y in (-5.4, 4.9):
    body.box(-.3, .3, y, y + .5, -23.5, -10.5)
    body.hull([(x + a, y + b, z + c) for x, z in ((-.4, -21.3), (-3.9, -23.8)) for a in (-.3, .3) for b in (0, .5) for c in (-.3, .3)])
    body.hull([(x + a, y + b, z + c) for x, z in ((3, -17), (5.4, -19.8)) for a in (-.3, .3) for b in (0, .5) for c in (-.3, .3)])
for x, z in ((3, -17), (-3.9, -23.8)):
    body.box(x - .3, x + .3, -4.9, 4.9, z - .4, z + .4)
curve = [(4.8, -20.2), (5, -23.5), (4, -25.7), (2, -26.8), (-2.4, -26.8)]
inner = [(4.1, -20.2), (4.1, -23), (3.2, -24.4), (1.6, -25.3), (-2.4, -25.3)]
for i in range(4):
    body.hull([(x, y, z) for x, z in (*curve[i:i + 2], *inner[i:i + 2]) for y in (-4.7, 4.7)])
car.riders(-.5, (-2.8, 2.8), -24.5, -18.6, -13.6, legs=(-27.5, -22.5))
