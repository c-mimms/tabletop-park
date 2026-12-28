# Making a shape

A shape is a set of simple solids that the game's own sprites are laid over. You write the solids. The compiler
cuts them up and picks the sprite that shows each piece best. The goal: right from the game's four angles, and
right from every angle between them.

Each object has one file here, `shapes/NAME.py`, which defines `shape`. NAME is the object's identifier.

## Steps

Run everything from the repository folder.

1. **Collect the pictures:** `zsh tools/stand.sh NAME`. Skip this if `out/stand/NAME/sprites.json` exists.
2. **Look at them:** `python3 tools/sprites.py NAME`, then read `out/shapes/NAME.frames.png` (put together) and
   `out/shapes/NAME.sprites.png` (each picture alone). Grid lines are 16 pixels apart. The red cross is (0, 0, 0).
   Then enlarge what you need to measure: `python3 tools/closeup.py NAME o3 o4:1` writes `out/shapes/NAME.close.png`,
   on a grid labelled in pixels. Those are the `across` and `down` of the table below. Never guess a size that you can read off.
3. **Write the file.** Copy the nearest example.
4. **Compile and score:** `python3 tools/shape.py NAME [FRAME]`. Read `out/shapes/NAME.png` (`NAME.FRAME.png` if you
   named a frame). Rows: the game, ours from the same angles, outline errors in red, then three in-between angles.
   For other angles, enlarged: `python3 tools/closeup.py NAME FRAME UP TURN...`, for example `0 20 .5 1.5`.
5. **Fix and repeat** until it meets the pass marks.
6. **See it in the real engine:** `zsh tools/lawn.sh NAME [SCALE] [HEIGHT]`, then read `out/shapes/NAME.lawn.png`.

**Large scenery** has one picture per tile. Use `shape.tiles(parts)` in place of `shape.views(...)`; the solids then cover
the whole object. The fitter ignores gaps in cut-out panels and railings. Do not trust the score alone for thin statues:
a hull with cut-out pixels scores well and still looks torn in between. Copy `tools/beds.py` for flowers.

## Reading sizes

A tile is 32 units. Heights are in screen pixels. For a point (x, y, z) in view 0:

    across = y - x          down = (x + y) / 2 - z

| View | across | down | lower left wall | lower right wall |
|---|---|---|---|---|
| 0 | y - x | (x + y) / 2 - z | +x | +y |
| 1 | -x - y | (y - x) / 2 - z | +y | -x |
| 2 | x - y | -(x + y) / 2 - z | -x | -y |
| 3 | x + y | (x - y) / 2 - z | -y | +x |

One point in one picture gives two equations for three unknowns. Get the third from symmetry (a point on the axis
has x = 0 and y = 0), from a mirrored point, or from the same point in another view.

## Building

`tools/shapekit.py` has the solids: `box, taper, tower, prism, gable, ring, lathe, bar, hull, panel, stand`,
plus `tube` (an open ring) and `lining` (the inside of a room). All but the last two are convex. Build anything else from several.

- `cut=True` leaves the picture's gaps open: windows, railings, spokes. Without it gaps are filled.
- Tilt and turn with `parts.moved(tilt(degrees, centre, axis))`. Never do it by hand: heights are squeezed.
- Parts in one `Parts` hide each other. Pictures that the game draws separately (supports, riders, the front and
  back of a hut) need a separate `Parts` each.
- Thin things and people: `panel`, or `stand`, which turns to face the viewer.
- Two faces in the same plane flicker. Keep them .05 apart. Solids stacked end to end can show a line: overlap them by .1.
- A `panel` does not hide what is behind it, so its pixels also land on that. Use a thin `box` if that shows.
- `overlay=True` in `views()` is for a picture that lies on top of another one: glass, a sign, riders in front.
- Shapes that share a design import it from a module in `tools/`, as the two castle huts do.
- `Shape.data['frames'][n]['views'][i]` holds view `(i + shape.data['direction']) & 3`, not view i.
- For something that moves, work out the angle of each frame. Find the step first (often 5 degrees), then check
  the first, middle and last frame.

Examples: `rct2.ride.drnks.py` (shop), `rct2.ride.hhbuild.py` (building), `rct2.ride.swsh1.py` (moving ride with riders),
`rct2.station.plain.py` and `rct2.station.wooden.py` (station huts, through `tools/huts.py`),
`rct2.station.abstract.py` (glass), `rct2.station.jungle.py` (a flat floor of one colour, and an open building).

## Pass marks

- At least 94% of the outline within one pixel on average, and no view below 90%.
- At most about 550 faces a picture.
- `without a shape:` lists only floor and fence pictures (`g22134` to `g22141`, `g22362` to `g22437`).

The score measures only outlines. Most faults do not show in it, so look at the in-between rows and the engine picture for:

- holes, or walls missing where a door or window should be;
- one part's pixels on another part, such as roof on a wall or a floor smeared up a wall;
- streaks, stray strips above a roof, or dashes along an edge;
- roofs with the wrong slope: compare the in-between angles with what the building should be.

Report what still looks wrong. A plain list of faults is worth more than a good score.

## Station huts: two traps

- If a hut has side windows or columns, pass `windows` to `huts()`. Without it the lawn shows through them.
- The `z` of `door` must reach above the tallest door opening, on the exit too. If it is too low, a strip of lawn shows over the door.
- `behind` changes only the back pictures of the entrance. Give the exit its own if it needs one.
- A back picture holds the far side of the door wall and what is seen through the door. Everything else is in the front picture.

## Things that turn with the viewer

The engine turns the car of a tower ride, so the viewer always sees the front of it. Give each view parts of its own,
made with `Parts(only=view)`: that view then gets every face it can see. Without `only`, each view keeps just the
faces that it sees best, and the turned car has gaps. `rct2.ride.obs1.py` is the example.

## Riders and other small moving pictures

Give each rider picture `Parts().stand(x, y)`, with x and y at its seat. The whole picture then stands there and turns to
the viewer. Move it about 3 units towards the viewer of that view, so that the seat does not hide it.
`rct2.ride.fwh1.py` is the example. To find the seats, work back from where the pictures lie in all four views.

Look at the ride running in a real level too, with guests on it. A ride that is standing still hides faults.

## Let the computer do the measuring

Do not hunt for exact sizes by hand. Get the parts and their order right with rough numbers, then let a fitter tune them.
Write every number that may change with a decimal point (`12.0`); numbers without one stay as they are.
Equal numbers on one line move together, so use the same number twice for things that must stay symmetrical.

| What | Tool | Typical time |
|---|---|---|
| Ride car | `python3 tools/fitcar.py NAME --rounds 25` | 2 to 10 seconds |
| Flat ride, building | `python3 tools/fitshape.py NAME` | under a minute |
| Rigid part that moves each frame | `python3 tools/fitposes.py NAME IMAGE FRAME-FRAME...` | seconds |
| Track profile | `python3 tools/fittrack.py STYLE RIDE_TYPE "TRACK_TYPE..."` | about a minute |

All but `fitposes.py` take `--check`, which scores without changing the file. A fitter cannot add a missing part or see
a wrong colour. If it stalls far from the pass marks, the design is wrong: add a part or change how something turns.
A part that grows to an odd size is a sign of the same.

## Ride cars

1. `python3 tools/carsheets.py OUT.png NAME` draws the car side on, from the front, from behind and at two slants,
   over a 4-pixel grid. The front of a car is at negative x and its left side at negative y.
2. Write the file from the nearest existing car, through `Car` in `tools/carkit.py`. `loft(ribs)` makes a solid body and
   `trough(ribs)` an open hull. The file must end up with a global called `shape`.
3. Run `fitcar.py`, then `shape.py`, then `python3 tools/carposes.py OUT.png NAME`, and look at the result.
4. A car that swings or spins needs `shape.swing`. Check it with the `poses` program. Use only swing numbers that the
   car has pictures for: past those the program reads the next pictures and reports nonsense.

## Pictures that move or meet

`picture(..., at=(x, y))` is for a picture that the ride itself moves along x and z. `beside=` names the picture whose
parts share its space, so that each face goes to the one that shows it.

## Track profiles

`shapes/track/STYLE.txt` holds a cross-section that the engine sweeps along the path of the train. The reader is
`readSections` in `engine/track.cpp`. Sides are measured from the middle and heights from the base of flat track.

- `lean SMALL LARGE [CENTRE]`: the two bank angles, and how high above the base the track turns when it banks. Without
  CENTRE it turns where the train is. A trough turns about a point inside itself, so it needs one.
- `strip`, `sheet`, `tube`, `arc`, `box`, `tie` and `post` make the parts. Anything to one side is mirrored.
- `track N N ...` starts another section for those track types.

Always fit flat, sloped and banked pieces together, or one gets better while the others get worse.

## Large scenery

- End with `shape.tiles(parts)`.
- `shape.nudge(view, across, down)` moves the pictures of one view by whole pixels. Use it when the game does not turn the object about its middle (the mine shaft).
- Set `part.views` when neighbouring faces take different light from different views. The sphinx uses views 0 and 2 for its body, and splits its head down the middle.
