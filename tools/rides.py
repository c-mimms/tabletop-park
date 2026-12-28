"""Assemble the Ferris wheel and spiral slide from their sprites, as OpenRCT2 draws them.

View coordinates: the ride's footprint centre at ground level is the origin.
screen_x = y - x, screen_y = (x + y) / 2 - z. Each draw is (Sprite, screen_x, screen_y, kind).
"""
import os
import numpy as np
import rct2

FIRST_COLOUR_TABLE = 4915
GREY, WHITE, LIGHT_BLUE, YELLOW, BORDEAUX_RED, BRIGHT_RED = 1, 2, 7, 18, 26, 28
SLIDE = 20548
SUPPORTS = 22150
FLOOR_SE_SW, FLOOR_SW, FLOOR_SE = 22134, 22135, 22136
FENCE_NE, FENCE_SE, FENCE_SW, FENCE_NW = 22138, 22139, 22140, 22141


def project(x, y, z=0):
    return y - x, (x + y) // 2 - z


class Rides:
    def __init__(self, originals):
        self.g1 = rct2.load_g1(os.path.join(originals, 'g1.dat'))
        self.fwh = rct2.load_object(os.path.join(originals, 'FWH1.DAT'))[1]
        self.palette = rct2.load_object(os.path.join(originals, 'WTRCYAN.DAT'))[1].palette(0)

    def table(self, primary, secondary):
        return rct2.remap_table(self.g1, FIRST_COLOUR_TABLE, primary, secondary)

    def slide(self, direction, rider=None, surround=True):
        def at(n, x, y, kind):
            return (self.g1.sprite(SLIDE + n), *project(x, y), kind)

        back, right, left, front = (-32, -32), (-32, 0), (0, -32), (0, 0)
        out = []
        if surround:
            out += [at(14 + (direction & 1), *t, 'base') for t in (back, right, left, front)]
            out += [at(19, *back, 'fence'), at(16, *back, 'fence'), at(16, *right, 'fence'), at(19, *left, 'fence')]

        def piece(n, tile, kind='body'):
            return at(n, tile[0] + 16, tile[1] + 16, kind)

        if direction in (1, 2):
            out.append(piece(11 + direction, front, 'inside'))
        out += [piece(direction * 3 + 2, right), piece(direction * 3, left), piece(direction * 3 + 1, front)]
        if rider is not None:
            out.append(piece(20 + 46 * direction + rider, front, 'rider'))
        if surround:
            out += [at(17, *right, 'fence'), at(18, *left, 'fence'), at(17, *front, 'fence'), at(18, *front, 'fence')]
        return out

    def wheel(self, direction, frame=0, riders=(), surround=True):
        out, end = [], []
        if surround:
            for i, along in enumerate((-64, -32, 0, 32)):
                x, y = (-16, along) if direction & 1 else (along, -16)
                near_end = i == 3
                if direction & 1:
                    floor = FLOOR_SE_SW if near_end else FLOOR_SW
                    fences = [FENCE_NE] + [FENCE_NW] * (i == 0)
                    front = [FENCE_SW] + [FENCE_SE] * near_end
                else:
                    floor = FLOOR_SE_SW if near_end else FLOOR_SE
                    fences = [FENCE_NW] + [FENCE_NE] * (i == 0)
                    front = [FENCE_SE] + [FENCE_SW] * near_end
                at = project(x, y)
                out.append((self.g1.sprite(floor), *at, 'base'))
                out += [(self.g1.sprite(n), *at, 'fence') for n in fences]
                end += [(self.g1.sprite(n), *at, 'fence') for n in front]
        at = project(-16, -16, 7)
        support = SUPPORTS + (direction & 1) * 2
        out.append((self.g1.sprite(support), *at, 'support'))
        out.append((self.fwh.sprite(3 + direction * 8 + frame), *at, 'wheel'))
        out += [(self.fwh.sprite(35 + direction * 128 + r % 128), *at, 'rider') for r in riders]
        out.append((self.g1.sprite(support + 1), *at, 'support'))
        return out + end


def compose(draws, palette, table_for, size, origin):
    """Paint draws in order. table_for(kind) gives the recolour table. Returns RGBA."""
    canvas = np.zeros((size[1], size[0], 4), np.uint8)
    for sprite, sx, sy, kind in draws:
        h, w = sprite.mask.shape
        x, y = origin[0] + sx + sprite.x, origin[1] + sy + sprite.y
        if x < 0 or y < 0 or x + w > size[0] or y + h > size[1]:
            raise ValueError(f'image {sprite.index} falls outside the canvas')
        area = canvas[y:y + h, x:x + w]
        area[sprite.mask] = rct2.rgba(sprite, palette, table_for(kind))[sprite.mask]
    return canvas
