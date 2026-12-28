from carkit import Car
from shapekit import Shape

shape = Shape('rct1.ride.mine_trains')
engine = Car(shape, 0)
body = engine.body
body.box(-10.1, 9.9, -6.1, 6.1, 0., 3.6)
body.box(8.9, 10., -6., 6., 1.9, 10.8)
engine.walls(4., 9.2, 6.5, 2.1, 10.6)
body.box(-1.5, 1.6, -6.3, 6.3, 1.4, 10.8)
body.box(4.2, 8.8, -5.6, 5.6, 2., 4.2)
engine.loft([(-9., 3., 3.8, 11.7), (-.2, 3., 3.8, 11.7)])
body.box(-9., -7., -5.7, 5.7, 1.9, 4.9)
engine.loft([(-8.5, 5.5, 5.2, 10.2), (-7., 5.5, 5.2, 10.2)])
body.taper((-7.2, -6.2, -.7, .7), 10.9, (-8.9, -6., -2.1, 2.1), 16.4)
body.taper((-5.9, -7.8, -1.7, 1.7), 16.2, (-6.7, -7.5, -.9, .9), 19.)
engine.riders(6.5, (-3.1, 3.1), 7., 12.2, 17.4, legs=(2.5, 7.))

car = Car(shape, 1)
body = car.body
body.box(-10.5, 10.1, -6.4, 6.4, .1, 1.)
body.box(8.9, 10., -6., 6., 1.8, 10.8)
body.box(.3, 2.3, -5.6, 5.6, 2.3, 10.6)
body.box(-10.1, -8.6, -6.1, 6.1, 1.3, 10.5)
car.walls(4.1, 10.6, 5.9, 1.8, 10.4)
car.walls(-4.5, 1., 6.5, 1.6, 10.4)
car.walls(-9.1, -6.5, 5.9, 1.9, 11.2)
body.box(5.9, 8.7, -4.2, 4.2, 2., 8.5)
body.box(-3.9, .5, -5.7, 5.7, 1.9, 7.4)
for x in (-1.7, 6.4):
    car.riders(x, (-3.1, 3.1), 6.1, 12.3, 17.5, legs=(3.5, 7.4))
