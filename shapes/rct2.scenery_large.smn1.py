"""Mine shaft: a timber tower with two winding wheels, and an engine house with a sloping roof and a chimney."""
import numpy as np

from shapekit import Parts, Shape

shape = Shape('rct2.scenery_large.smn1')
parts = Parts()
X, Y, FOOT, HEAD, FLOOR, DECK, SIDE, RAIL = 8.7, 16.9, 19.4, 9.4, 5.5, 59.9, 14.5, 68.9
corners = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
low = [(X + a * FOOT, Y + b * FOOT, FLOOR) for a, b in corners]
high = [(X + a * HEAD, Y + b * HEAD, DECK) for a, b in corners]
for i in range(4):
    parts.bar(low[i], high[i], 4)
    parts.panel([low[i], low[i - 1], high[i - 1], high[i]], cut=True)
parts.panel(low, cut=True)
parts.box(X - SIDE, X + SIDE, Y - SIDE, Y + SIDE, DECK, 61.9)
deck = [(X + a * SIDE, Y + b * SIDE) for a, b in corners]
for i in range(4):
    parts.panel([(*deck[i], 61.9), (*deck[i - 1], 61.9), (*deck[i - 1], RAIL), (*deck[i], RAIL)], cut=True)
for y in (12.2, 24.8):
    parts.hull([(12.4 + 11.5 * np.cos(t), y + s, 71.9 + 15.9 * np.sin(t)) for t in np.arange(12) * np.pi / 6 for s in (-1, 1)], cut=True)

X0, X1, Y0, Y1, TALL, SHORT = 48.9, 72.5, 0., 38.5, 53.4, 31.8
parts.hull([(x, y, z) for x, t in ((X0, TALL), (X1, SHORT)) for y in (Y0, Y1) for z in (3.3, t)])
parts.hull([(x, y, z) for x, t in ((47.6, 58.), (72.8, 34.1)) for y in (-0., 41.6) for z in (t, t - 3)])
parts.lathe(68.6, 30.8, [(4., 19.6), (2.7, 73.7)])
parts.box(X1, 81.8, 11.3, 28., 2., 18.)
parts.lathe(60.2, -4.8, [(4.8, 0.), (4.8, 27.2)])
parts.lathe(55.4, -4.5, [(1.1, 28.), (1.1, 41.2)])
parts.hull([(x, y, z) for x, y in ((66.6, -12.2), (75.2, -12.2), (75.2, -1.4), (66.6, -1.4)) for z in (4.2, 11.3)], cut=True)
for x, y in ((56.6, 42.1), (5., -2.), (25.1, -6.8)):
    parts.lathe(x, y, [(5, 0), (7, 6), (5, 11)])
shape.nudge(1, 4, 0)
shape.nudge(3, 4, 0)
shape.tiles(parts)
