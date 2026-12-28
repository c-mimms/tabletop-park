"""Information kiosk: a round wooden counter, an open dark hatch, a conical roof and a blue "i" cube on top.

The game draws it a little above the ground. The counter is carried down to the ground."""
from shapekit import Parts, Shape

kiosk = Parts()
kiosk.ring(.3, .3, 15, 15.6, 0, 3, 16).ring(.3, .3, 15.6, 15.6, 3, 10.5, 16)
kiosk.ring(.3, .3, 12.5, 12.5, 10.4, 19, 16)
kiosk.lathe(.3, .3, [(16, 17), (16, 18.8), (3.4, 31.5)], 16)
kiosk.ring(0, 0, 3.4, 3, 31, 40.2, 8)
kiosk.box(-4.5, 4.5, -4.5, 4.5, 40, 50.5)

shape = Shape('rct2.ride.infok')
shape.views(['o3', 'o4', 'o5', 'o6'], kiosk)
