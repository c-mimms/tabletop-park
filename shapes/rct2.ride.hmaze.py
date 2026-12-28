"""Maze: each wall and post is an object of its own, centred on where it stands, in four styles.

A wall shows a different picture from each side, so its name and view together say which wall it is."""
from shapekit import Parts, Shape

FILL, INNER_X, INNER_Y, TOP_LEFT, TOP_RIGHT, BOTTOM_RIGHT, BOTTOM_LEFT, POST, POST_TOP_RIGHT, POST_TOP_LEFT, POST_BOTTOM_LEFT, POST_BOTTOM_RIGHT, CORNER = range(13)
WALLS = [TOP_LEFT, TOP_RIGHT, BOTTOM_RIGHT, BOTTOM_LEFT]
POSTS = [POST_TOP_LEFT, POST_TOP_RIGHT, POST_BOTTOM_RIGHT, POST_BOTTOM_LEFT]

shape = Shape('rct2.ride.hmaze')
for style, height in enumerate((14, 14, 12, 14)):
    first = 21938 + 13 * style

    def lay(pictures, x, y):
        shape.views([f'g{first + p}' for p in pictures], Parts().box(-x, x, -y, y, 0, height))

    lay([FILL] * 4, 6, 6)
    lay([INNER_X, INNER_Y] * 2, 6, 2)
    lay([INNER_Y, INNER_X] * 2, 2, 6)
    lay([POST] * 4, 2, 2)
    lay([CORNER] * 4, 1, 1)
    for side in range(4):
        long, short = (6, 1) if side % 2 == 0 else (1, 6)
        lay(WALLS[side:] + WALLS[:side], long, short)
        long, short = (2, 1) if side % 2 == 0 else (1, 2)
        lay(POSTS[side:] + POSTS[:side], long, short)
