from carkit import Car
from shapekit import Shape

shape = Shape('rct1.ride.streamlined_monorail_trains')


def cabin(car, x0, x1):
    car.body.hull([(x, y * s, z) for x in (x0, x1) for s in (-1, 1) for y, z in ((8.4, -.4), (8.4, 4.9))])
    car.body.hull([(x, y * s, z) for x in (x0, x1) for s in (-1, 1) for y, z in ((8.8, 5.8), (7.9, 16.2), (7.2, 20.5))])
    for y in (-6.3, 6.3):
        car.body.box(x0, x1, y - .9, y + .9, -2.3, -.9)


cabin(Car(shape, 0), -16.6, 16.6)
for number, way in ((1, -1), (2, 1)):
    car = Car(shape, number)
    cabin(car, *sorted((way * 5., way * -16.6)))
    ribs = [(4.8, 6.5, -2.4, 17.5), (7., 7.1, -1.6, 19.), (11.5, 7.3, 1.4, 11.5), (14.5, 4.8, 2.3, 11.), (17., .7, 4.8, 7.7)]
    for (xa, wa, la, ha), (xb, wb, lb, hb) in zip(ribs, ribs[1:]):
        car.body.hull([(way * x, y * s, z) for x, w, low, high in ((xa, wa, la, ha), (xb, wb, lb, hb)) for s in (-1, 1)
                       for y, z in ((w * .8, low), (w, low + (high - low) * .6), (w * .8, low + (high - low) * .7), (w * .8, high))])
