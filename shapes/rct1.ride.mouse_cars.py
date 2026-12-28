from carkit import Car
from shapekit import Shape

car = Car(Shape('rct1.ride.mouse_cars'))
shape, body = car.shape, car.body
shape.swing = 12, -9, 'turns'
body.hull([(x, y, z) for x in (-2.6, 9.9) for y, z in ((-3.4, -.8), (3.4, -.8), (-5.2, 1), (5.2, 1))])
car.walls(-2.6, 9.9, 5.2, 1, 6.6)
body.box(9.2, 9.9, -4.6, 4.6, 1, 6.6)
body.hull([(-2, y, z) for y, z in ((-3.4, -.8), (3.4, -.8), (-5.2, 1), (5.2, 1), (-5.2, 6.6), (5.2, 6.6), (-3.6, 8.2), (3.6, 8.2))]
          + [(-6, y, z) for y in (-4.4, 4.4) for z in (-.6, 5)] + [(-9.8, y, z) for y in (-1.4, 1.4) for z in (.6, 2.2)])
for y in (-5.4, 5.4):
    body.box(-3.1, -2.5, y - .3, y + .3, 4, 10.2)
    body.box(1.2, 5.8, y - .3, y + .3, 6.6, 8.2)
body.box(-3.1, -2.5, -5.4, 5.4, 9.5, 10.2)
body.box(7.8, 9.2, -4.4, 4.4, 1, 7.4)
body.box(7.8, 9.2, -2.5, 2.5, 7.4, 12)
car.riders((5.1, .9), (0, 0), 4, 9.2, 13.8, legs=(2, 5), broad=3)
