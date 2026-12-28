"""Write engine/scrolls.h: where each kind of scrolling sign puts the columns of its text.

The game slants its sign text while it draws it. This table lets the 3D signs show the same text flat.
Each run is a stretch of columns along one straight line of the slanted picture."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / 'reference/OpenRCT2/src/openrct2/drawing/ScrollingText.cpp'


def points(body):
    for x, y, plain in re.findall(r'\(\s*(-?\d+)\s*,\s*(-?\d+)\s*\)|(-?\d+)', re.sub(r'//.*', '', body)):
        if plain == '-1':
            return
        yield (int(x), int(y)) if not plain else None


def runs(places, slopes, slack):
    """Longest stretches that fit row = start + slope * column within the slack."""
    out, i = [], 0
    while i < len(places):
        if places[i] is None:
            i += 1
            continue
        best = None
        for slope in slopes:
            low, high, j = -1e9, 1e9, i
            while j < len(places) and places[j] is not None and places[j][0] == places[i][0] + j - i:
                row = places[j][1] - slope * (j - i)
                if max(low, row - slack) > min(high, row + slack) - .4:
                    break
                low, high, j = max(low, row - slack), min(high, row + slack), j + 1
            if best is None or j > best[0]:
                best = j, slope, (low + high) / 2
        end, slope, row = best
        out.append((i, end - i, places[i][0], row, slope))
        i = end
    return out


def straight(places):
    """Signs lean by half a pixel per column. The curved ones need other slants and a looser fit."""
    clean = runs(places, (0, .5, -.5), .5)
    if len(clean) <= 2:
        return clean
    loose = runs(places, [n / 20 for n in range(-20, 21)], .8)
    return min(clean, loose, key=len)


if __name__ == '__main__':
    modes = re.findall(r'int16_t kScrollPos(\d+)\[[^\]]*\]\s*=\s*\{(.*?)\};', SOURCE.read_text(), re.S)
    lines = ['// Written by tools/scrolls.py.', '#pragma once', '', '#include <vector>', '',
             'struct ScrollRun {', '    int column, length, x;', '    float row, slope;', '};', '',
             'inline const std::vector<ScrollRun> kScrollRuns[] = {']
    for expected, (number, body) in enumerate(modes):
        assert int(number) == expected
        found = straight(list(points(body)))
        lines.append('    {' + ', '.join(f'{{{c}, {n}, {x}, {row:g}f, {slope:g}f}}' for c, n, x, row, slope in found) + '},')
        print(number, len(found))
    text = '\n'.join(lines + ['};', ''])
    text = re.sub(r'(?<![\d.])(-?\d+)f', r'\1.f', text)
    (ROOT / 'engine/scrolls.h').write_text(text)
