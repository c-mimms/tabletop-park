from carkit import Car
from shapekit import Shape

car = Car(Shape('rct1.ride.rocket_cars'))
shape, body = car.shape, car.body
car.loft([(-13.8, 4.2, 3.3, 5.5), (-10., 6.8, .2, 7.8), (-8.5, 3.9, -1.1, 10.), (-7.2, 3.9, -0., 10.)])
car.loft([(-8.6, 6.3, -.2, 2.3), (9.6, 6.3, -.2, 2.3)])
car.walls(-6.5, 10., 7.2, 1.1, 4.7)
body.box(-7.2, -4.4, -5.5, 5.5, 3., 7.1)
for x, top in ((1.7, 10.5), (9.4, 12.5)):
    body.hull([(x + dx, y * s, z) for dx in (0, .9) for s in (-1, 1) for y, z in ((6., 1.), (6.2, 6.3), (5., 8.2), (.9, top))])
body.hull([(x, y * s, z) for x in (10.6, 11.7) for s in (-1, 1) for y, z in ((4.9, -0.), (5.7, 3.), (5.7, 8.2), (4.9, 11.7), (3., 14.4))])
car.loft([(11.8, 2.5, 4.7, 12.1), (14.4, 2.5, 4.7, 12.1)])
for y in (-5., 5.):
    body.box(11.9, 14.4, y - 1.4, y + 1.4, 1.4, 4.6)
car.riders((6.9, 0.), (0, 0), 3.7, 9.8, 14.2, legs=(1.5, 7.5), broad=2.8)
