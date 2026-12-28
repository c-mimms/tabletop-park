from carkit import Car
from shapekit import Shape

car = Car(Shape('rct1.ride.mine_cars'))
shape, body = car.shape, car.body
shape.swing = 12, -9, 'turns'
body.box(-8.9, 8.9, -5.6, 5.6, -.7, .8)
car.walls(-9.4, 9.4, 6.1, -.6, 8, .7)
for x in (-9.4, 8.7):
    body.box(x, x + .7, -5.4, 5.4, -.6, 8)
for y in (-5.7, 5.7):
    body.box(-.6, 4.2, y - .3, y + .3, 8, 9.8)
body.box(-1, 0, -5.4, 5.4, .8, 5)
body.box(3.6, 8.7, -5.4, 5.4, .8, 3.5)
car.riders((6.3, 2.2), (0, 0), 3.5, 8.6, 13.8, legs=(1, 4.5), broad=3)
