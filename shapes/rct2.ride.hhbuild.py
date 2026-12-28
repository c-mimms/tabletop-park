from shapekit import Parts, Shape

shape = Shape('rct2.ride.hhbuild')


def square(h):
    return -h, h, -h, h


house = Parts()
house.box(-37, 37, -37, 37, 2, 40)
house.taper(square(45), 37, square(45), 39)
house.taper(square(45), 39, square(30), 47.5)
house.box(-30, 30, -30, 30, 47, 82)
house.taper(square(33), 79, square(33), 81)
house.taper(square(33), 81, square(20), 87)
house.box(-20.5, 22, -8.5, 20.5, 82, 128)
house.box(-19, 21, -20, -7.5, 84, 91)
house.taper((-24, 26, -12, 24), 124, (-24, 26, -12, 24), 126)
house.taper((-24, 26, -12, 24), 126, (-19, 21, -4, 16), 134)
house.taper((-19, 21, -4, 16), 134, (-12, 14, 5, 7), 149)
for x in (-1, 1):
    for y in (-1, 1):
        house.ring(39.5 * x, 39.5 * y, 2.5, 2.5, 3, 37, 6)
        house.lathe(43 * x, 43 * y, [(2, 37), (3.5, 39), (3.5, 43), (1, 46)], 6)
        house.lathe(30.5 * x, 30.5 * y, [(2, 80), (4, 83), (4, 86), (1, 89)], 6)
        house.lathe(1 + 23.5 * x, 6 + 16.5 * y, [(2, 125), (4, 128), (4, 131), (1, 134)], 6)
    house.lathe(1 + 13 * x, 6, [(2, 148), (3, 151), (3, 155), (1, 158)], 6)

shape.views(['o3', 'o4', 'o5', 'o6'], house)
for view in range(4):
    for frame in range(18):
        shape.picture(f'o{7 + view * 18 + frame}', view, house, overlay=True, clip=True)
