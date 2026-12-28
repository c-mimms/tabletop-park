from carkit import Car
from shapekit import Shape

shape = Shape('rct1.ride.corkscrew_trains')


def seats(car, x):
    car.body.box(x - 3.4, x + 0., -6.5, 6.5, 3.7, 7.5)
    for y in (-1.7, 1.7):
        car.body.box(x, x + .9, y - 1.1, y + 1.1, 6.3, 12.2)
        car.body.hull([(x + dx, y + dy, z) for dy in (-3., 3.) for dx, z in ((.2, 6.3), (.2, 12.2), (-1.3, 13.), (-3.4, 6.3))])


lead = Car(shape, 0)
body = lead.body
lead.loft([(-14.1, 4.6, 3.6, 5.), (-9.9, 5.8, 1.3, 6.9), (-3.6, 5., .3, 8.7)], .1)
body.box(-4., 14.4, -6., 6., .3, 3.3)
body.box(13.2, 15.1, -5.2, 5.2, .4, 8.9)
lead.walls(3.7, 6.6, 5.5, 3.7, 7.6)
lead.walls(-4.2, 3.8, 5.9, 3.8, 6.)
lead.walls(6.2, 13.6, 4.9, 4., 5.2)
lead.wheels((-5.9, 11.2), 5.1, 6.4, 1.1, 2.2)
seats(lead, 5.)
seats(lead, 14.1)
for x in (1.3, 10.8):
    lead.riders(x, (-2.6, 2.6), 5.4, 8.7, 14.6, legs=(3.6, 6.1))

car = Car(shape, 1)
body = car.body
body.box(-9.7, 10.2, -6.1, 6.1, .3, 3.4)
body.box(9.9, 10.9, -4.9, 4.9, .4, 8.2)
body.box(-8.8, -7.2, -6., 6., .8, 8.2)
car.walls(-.6, 2.5, 5.5, 3.8, 7.8)
car.walls(-9.6, -.5, 6.6, 3.6, 6.3)
car.walls(2.3, 9.6, 5.9, 3.7, 6.1)
car.wheels((7.2,), 5.3, 6.5, 1.5, 2.4)
seats(car, .7)
seats(car, 10.1)
for x in (-2.5, 6.9):
    car.riders(x, (-2.6, 2.6), 5.6, 9., 14.7, legs=(3.5, 6.2))
