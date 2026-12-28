from carkit import Car
from shapekit import Shape

car = Car(Shape('rct1.ride.suspended_swinging_cars'))
shape, body = car.shape, car.body
shape.swing = 18, -2.4, 'hangs'
for x0, x1 in ((2.8, 7.1), (-8.5, -3.5)):
    body.box(x0, x1, -7.8, 7.8, -2.3, -.9)
    for y in (-7.8, 5.6):
        body.box(x0, x1, y, y + 2.2, -.9, .6)

rim = [(11.3, -4.5), (8.5, -7), (-12.5, -7), (-17, -4.5), (-17, 4.5), (-12.5, 7), (8.5, 7), (11.3, 4.5)]
body.hull([(-2 + (x + 2) * .86, y * .86, z) for x, y in rim for z in (-22.4, -18.5)])
for i, a in enumerate(rim):
    b = rim[(i + 1) % len(rim)]
    body.hull([(-2 + (x + 2) * s, y * s, z) for x, y in (a, b) for s, z in ((.9, -19), (1, -17), (1, -14), (.93, -14), (.83, -19))])
body.box(-4.2, -1.4, -1, 1, -24.5, -22)

for x in (0, -11.2):
    body.box(x + 3.6, x + 5.6, -6, 6, -19, -4)
    body.box(x, x + 3.6, -6, 6, -19, -15)
    for y in (-6.4, -2, .8, 5.2):
        body.box(x - .8, x + .4, y, y + 1.2, -14.5, -6)
    body.box(x + 3.6, x + 5, -1, 1, -4, -2.4)
car.riders(-9.4, (-3.2, 3.2), -15, -9.4, -4.6, legs=(-16, -11.5))
car.riders(1.8, (-3.2, 3.2), -15, -9.4, -4.6, legs=(-16, -11.5))
