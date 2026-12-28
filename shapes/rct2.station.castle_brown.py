"""Castle station huts in brown stone: battlements round a sunken roof, and a turret on the entrance."""
from covers import covers
from castle import castle

shape = castle('rct2.station.castle_brown')
covers(shape, (16, 30), (0, 38), rise=10)
