"""Tune the numbers with a decimal point in a track cross-section until its outline matches the game's.

    python3 tools/fittrack.py STYLE RIDE_TYPE "TRACK_TYPE..." [--rounds N] [--check]

Only numbers in the section that covers the given track types change. The first section is used if none names them.
"""
import argparse, os, re, shutil, subprocess, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOME = ROOT / 'out/home'
PARK = HOME / 'rct1/Scenarios/sc3.sc4'
NUMBER = re.compile(r'(?<![\w.])-?\d*\.\d+')


def linked_home(folder):
    """A home folder that shares everything but the track sections."""
    (folder / 'shapes/track').mkdir(parents=True)
    for item in HOME.iterdir():
        if item.name != 'shapes':
            (folder / item.name).symlink_to(item)
    for item in (HOME / 'shapes').iterdir():
        if item.name != 'track':
            (folder / 'shapes' / item.name).symlink_to(item)
    for item in (ROOT / 'shapes/track').glob('*.txt'):
        shutil.copy(item, folder / 'shapes/track')
    return folder


def section(lines, tracks):
    """First and last line of the section that covers these tracks."""
    starts = [0] + [i for i, line in enumerate(lines) if line.startswith('track ')] + [len(lines)]
    for a, b in zip(starts[1:], starts[2:]):
        if set(tracks) & set(lines[a].split()[1:]):
            return a + 1, b
    return 0, starts[1]


def main():
    ask = argparse.ArgumentParser()
    ask.add_argument('style'); ask.add_argument('ride'); ask.add_argument('tracks')
    ask.add_argument('--rounds', type=int, default=12)
    ask.add_argument('--check', action='store_true')
    given = ask.parse_args()
    tracks = given.tracks.split()
    path = ROOT / f'shapes/track/{given.style}.txt'
    lines = path.read_text().splitlines()
    first, last = section(lines, tracks)
    before, text, after = ('\n'.join(part) for part in (lines[:first], lines[first:last], lines[last:]))
    joined = lambda body: '\n'.join(part for part in (before, body, after) if part) + '\n'
    start = [float(n) for n in NUMBER.findall(text)]

    def written(values):
        left = iter(values)
        return joined(NUMBER.sub(lambda _: f'{next(left):.2f}', text))

    workers = max(2, os.cpu_count() - 2)
    with tempfile.TemporaryDirectory() as scratch:
        free = [linked_home(Path(scratch) / str(i)) for i in range(workers)]

        def cost(values, details=False):
            home = free.pop()
            try:
                (home / f'shapes/track/{given.style}.txt').write_text(written(values))
                told = subprocess.run([ROOT / 'out/build-mac/pieces', home, PARK, given.ride, '1', home / 'x.ppm', *tracks],
                                      capture_output=True, text=True, stdin=subprocess.DEVNULL).stdout
            finally:
                free.append(home)
            # The program prints its table twice.
            found = dict(re.findall(r'^(\S+ from \d): .*?faces, (.*)$', told, re.M))
            if details:
                return found
            each = [sum(float(n) for n in re.findall(r'([\d.]+)%', line)) for line in found.values()]
            return sum(each) / len(each) if each else 1e9

        with ThreadPoolExecutor(workers) as pool:
            values, best = start, cost(start)
            print(f'start {best:.2f}% wrong (missing plus too much), {len(start)} numbers')
            if not given.check:
                step = 2.
                for turn in range(given.rounds):
                    tries = [values[:i] + [values[i] + d] + values[i + 1:] for i in range(len(values)) for d in (-step, step)]
                    costs = list(pool.map(cost, tries))
                    gains = sorted((c, i) for i, c in enumerate(costs) if c < best - .02)
                    # Try the best single changes together as well as alone.
                    mixes, mixed = [], list(values)
                    for c, i in gains[:8]:
                        mixed = list(mixed); mixed[i // 2] = tries[i][i // 2]; mixes.append(mixed)
                    if mixes:
                        together = list(pool.map(cost, mixes))
                        best = min(together); values = mixes[together.index(best)]
                    else:
                        step /= 2
                    print(f'round {turn + 1}: {best:.2f}%, step {step}', flush=True)
                    if step < .1:
                        break
                path.write_text(written(values))
            for name, line in cost(values, True).items():
                print(name, line)


main()
