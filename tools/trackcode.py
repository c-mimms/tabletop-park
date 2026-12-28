"""Read what the game knows about a track style out of the OpenRCT2 source: the path of every piece, its tiles, and the images drawn on each tile."""
import glob
import re


def flat_name(name):
    return name[0].lower() + name[1:]


class Source:
    def __init__(self, root, style):
        read = lambda p: open(f'{root}/{p}').read()
        self.paint, motion = read(f'paint/track/coaster/{style}.cpp'), read('ride/VehicleSubpositionData.cpp')
        self.data = '\n'.join(open(p).read() for p in [f'{root}/ride/TrackData.cpp', *glob.glob(f'{root}/ride/ted/*')])
        lists = dict(re.findall(r'CREATE_VEHICLE_INFO\(TrackVehicleInfo_(\w+), \{(.*?)\n\}\)', motion, re.S))
        table = motion[motion.index('TrackVehicleInfoListDefault[]'):]
        table = table[:table.index('};')]
        self.paths = {}
        for line in table.splitlines():
            m = re.search(r'&TrackVehicleInfo_(\w+),.*//\s*(\w+)', line)
            if m:
                rows = [[v.strip() for v in r.split(',')] for r in re.findall(r'\{([^{}]*)\}', lists[m[1]])]
                self.paths[flat_name(m[2])] = [(*map(int, r[:4]), *(v.split('::')[-1] for v in r[4:6])) for r in rows if len(r) >= 6]
        self.functions, cases = {}, []
        for line in self.paint[self.paint.index('case TrackElemType::flat:'):].splitlines():
            case, back = re.search(r'case TrackElemType::(\w+):', line), re.search(r'return (\w+);', line)
            if case:
                cases.append(case[1])
            elif back:
                self.functions.update(dict.fromkeys(cases, back[1])); cases = []
        self.shared = read('ride/TrackPaint.cpp')
        self.compiled = {}

    def tiles(self, piece):
        """Tile offsets of a piece in sequence order."""
        m = re.search(r'constexpr auto kTED' + piece[0].upper() + piece[1:] + r'\s*=\s*TrackElementDescriptor\{(.*?)\n    \};', self.data, re.S)
        text = m[1].split('.sequenceData = ')[1]
        source = re.match(r'kTED(\w+)\s*\.sequenceData(.*)', text, re.S)
        if source:
            return self.turn(self.tiles(flat_name(source[1])), source[2])
        out = []
        for name in re.findall(r'k\w+Seq\w+', text):
            c = re.search(r'SequenceDescriptor ' + name + r' = \{\s*\.clearance = \{ (-?\d+), (-?\d+), (-?\d+)', self.data)
            out.append(tuple(map(int, c.groups())))
        return out

    @staticmethod
    def turn(tiles, steps):
        """Apply the source's own rotate, flip, offset and reverse steps to a list of tile offsets."""
        for step, values in re.findall(r'\.(\w+)\(([^)]*)\)', steps):
            n = [int(v) for v in re.findall(r'-?\d+', values)]
            if step == 'rotate':
                for _ in range(n[0]):
                    tiles = [(y, -x, z) for x, y, z in tiles]
            elif step == 'flipXAxis':
                tiles = [(x, -y, z) for x, y, z in tiles]
            elif step in ('flipDiagonal', 'flipDiagonalStraight'):
                tiles = [(-y, -x, z) for x, y, z in tiles]
                if step.endswith('Straight'):
                    for i in range(1, len(tiles) - 1, 3):
                        tiles[i], tiles[i + 1] = tiles[i + 1], tiles[i]
            elif step == 'offset':
                tiles = [(x + n[0], y + n[1], z + n[2]) for x, y, z in tiles]
            elif step == 'reverse':
                tiles = [tiles[i] for i in n]
        return tiles

    def function(self, name):
        if name not in self.compiled:
            m = re.search(r'static void ' + name + r'\([^)]*\)\n\{\n(.*?)\n\}\n', self.paint, re.S)
            self.compiled[name] = self.translate(m[1])
        return self.compiled[name]

    def translate(self, body):
        """Turn one paint function into Python. Only images are kept; supports and tunnels are dropped."""
        maps, numbers = {}, lambda t: [int(n) for n in re.findall(r'\d+', t.split('{')[1])]
        body = re.sub(r'uint8_t map\[\d*\] = \{([^}]*)\};', lambda m: 'MAP(' + m[1] + ');', body)
        tokens = re.findall(r'\s+|switch \(\w+\)|case \d+:|default:|break;|return;|else if \([^\n]*\)|else|if \([^\n]*\)|[{}]|[^;{}]*?\((?:[^;]*?)\);|[^;\n]*;', re.sub(r'//[^\n]*', '', body) + '\n', re.S)
        out, depth, stack = ['def run(trackSequence, direction, draw, call):', ' pass'], 1, []
        put = lambda text: out.append(' ' * depth + text)
        for t in filter(None, (t.strip() for t in tokens)):
            if t == '{':
                stack.append(pending); depth += 1; put('pass')
                if pending == 'switch':
                    depth += 1
            elif t == '}':
                depth -= 2 if stack.pop() == 'switch' else 1
            elif t.startswith('switch'):
                put(f'for value in [{t[8:-1]}]:'); depth += 1; put('hit = False'); depth -= 1; pending = 'switch'
            elif t.startswith('case') or t == 'default:':
                depth -= 1; put(f'if hit or value == {t[5:-1]}:' if t != 'default:' else 'if True:'); depth += 1; put('hit = True')
            elif t == 'break;':
                put('break')
            elif t == 'return;':
                put('return')
            elif t.startswith(('if', 'else')):
                word = 'elif' if t.startswith('else if') else t.split(' ')[0]
                cond = t[t.index('(') + 1:-1] if '(' in t else ''
                known = re.fullmatch(r'(?:(?:direction|trackSequence) (?:==|>=|<=|<|>|!=) \d+(?: (?:\|\||&&) )?)+', cond)
                put(f"{word} {cond.replace('||', 'or').replace('&&', 'and') if known else 'False'}:" if cond else 'else:'); pending = 'if'
            elif 'WithIndex' in t:
                n = re.search(r'WithIndex\(\(?(\w+)', t)[1]
                x, y, z = re.search(r'\),\s*\{ ([^{}]*) \}', t)[1].split(',')
                if n.isdigit():
                    put(f"draw({n}, {x}, {y}, {z.replace('height', '0')}, {'Rotated' in t})")
            elif t.startswith('MAP('):
                maps['map'] = [int(n) for n in re.findall(r'\d+', t)]
            elif re.match(r'trackSequence = \w+\[trackSequence\];', t):
                name = re.match(r'trackSequence = (\w+)', t)[1]
                table = maps.get(name) or numbers(re.search(name + r'\[\] = \{[^}]*\}', self.shared)[0])
                put(f'trackSequence = {table}[trackSequence]')
            elif re.match(r'trackSequence -= \d+;', t):
                put(t[:-1])
            else:
                m = re.match(r'(\w+RCTrack\w+)\(\s*session, ride, ([^,]+), ([^,]+), height', t)
                if m:
                    put(f'call("{m[1]}", {m[2]}, {m[3]})')
        space = {}
        exec('\n'.join(out), space)
        return space['run']

    def images(self, piece, sequence, direction):
        """List of (g1 image, x, y, z) drawn for one tile, already turned to the view."""
        found = []

        def call(name, s, d):
            def draw(n, x, y, z, rotated):
                if rotated and d % 2:
                    x, y = y, x
                found.append((n, x, y, z))
            self.function(name)(s, d, draw, call)
        call(self.functions[piece], sequence, direction)
        return found
