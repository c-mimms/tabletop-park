from carkit import Car
from shapekit import Parts, Shape

car = Car(Shape('rct1.ride.swinging_lay_down_cars'))
shape, body = car.shape, car.body
shape.swing = 18, 0, 'hangs'
body.box(-1.2, .6, -1.2, 0., -4.3, .1)
body.box(-.4, .4, -.3, .5, -10.6, -.5)
for x in (-0., 0.):
    body.box(x - .6, x + .6, -1.9, 1.9, -12.7, -11.2)
    for y in (-1, 1):
        body.box(x - .7, x + .7, y * 2.4 - .7, y * 2.4 + .7, -17.5, -12.4)
for y in (-.3, .3):
    body.box(-2.1, 1.7, y - .5, y + .5, -12.1, -11.)
body.box(-5., 4., -3.3, 3.3, -17.2, -16.)

person = Parts(underside=True)
person.ring(-5., 0, .6, 2.6, -15.4, -11.6, 8)
person.ring(-4.6, 0, .2, 1.5, -11.6, -10.3, 8)
person.box(-3.9, .8, -2.9, 2.9, -16.5, -13.)
person.box(.9, 7.3, -1.8, 1.8, -16.6, -14.)
shape.views(car.row(1), person)
