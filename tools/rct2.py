"""Read RCT2 g1.dat and object .DAT files: sprites, offsets, palette, colour remaps."""
import struct
from dataclasses import dataclass
import numpy as np

TRANSPARENT, RLE, PALETTE = 1, 4, 8
OBJECT_RIDE, OBJECT_SMALL_SCENERY, OBJECT_WALL, OBJECT_WATER = 0, 1, 3, 9
HAS_FRAME_OFFSETS = 1 << 15
PRIMARY, SECONDARY, TERTIARY, REMAP_LEN = 243, 202, 46, 12


@dataclass
class Sprite:
    index: int
    x: int
    y: int
    flags: int
    pixels: np.ndarray  # palette indices
    mask: np.ndarray    # True where opaque


class Reader:
    def __init__(self, data, pos=0):
        self.data, self.pos = data, pos

    def take(self, fmt):
        values = struct.unpack_from('<' + fmt, self.data, self.pos)
        self.pos += struct.calcsize('<' + fmt)
        return values if len(values) > 1 else values[0]

    def skip(self, n):
        self.pos += n


def _rle(src):
    out, i = bytearray(), 0
    while i < len(src):
        code = src[i]
        if code & 128:
            out += src[i + 1:i + 2] * (257 - code)
            i += 2
        else:
            out += src[i + 1:i + code + 2]
            i += code + 2
    return bytes(out)


def _repeat(src):
    out, i = bytearray(), 0
    while i < len(src):
        if src[i] == 0xFF:
            out.append(src[i + 1])
            i += 2
        else:
            start = len(out) - (32 - (src[i] >> 3))
            out += out[start:start + (src[i] & 7) + 1]
            i += 1
    return bytes(out)


def _rotate(src):
    out, code = bytearray(), 1
    for b in src:
        out.append(((b >> code) | (b << (8 - code))) & 0xFF)
        code = (code + 2) % 8
    return bytes(out)


DECODERS = {0: bytes, 1: _rle, 2: lambda s: _repeat(_rle(s)), 3: _rotate}


class Images:
    def __init__(self, reader, count, size):
        self.headers = [reader.take('IhhhhHH') for _ in range(count)]
        self.data = reader.data[reader.pos:reader.pos + size]

    def __len__(self):
        return len(self.headers)

    def raw(self, i):
        return self.data[self.headers[i][0]:]

    def sprite(self, i):
        offset, w, h, x, y, flags, _ = self.headers[i]
        if flags & PALETTE:
            raise ValueError(f'image {i} is a palette')
        pixels = np.zeros((h, w), np.uint8)
        mask = np.zeros((h, w), bool)
        if flags & RLE:
            for row in range(h):
                p = offset + struct.unpack_from('<H', self.data, offset + row * 2)[0]
                while True:
                    n, start = self.data[p], self.data[p + 1]
                    run = n & 127
                    if start + run > w:
                        raise ValueError(f'image {i} row {row}: run exceeds width')
                    pixels[row, start:start + run] = np.frombuffer(self.data, np.uint8, run, p + 2)
                    mask[row, start:start + run] = True
                    p += 2 + run
                    if n & 128:
                        break
        elif w and h:
            pixels[:] = np.frombuffer(self.data, np.uint8, w * h, offset).reshape(h, w)
            mask[:] = pixels != 0 if flags & TRANSPARENT else True
        return Sprite(i, x, y, flags, pixels, mask)

    def palette(self, i=0):
        offset, count, _, start, _, flags, _ = self.headers[i]
        if not flags & PALETTE:
            raise ValueError(f'image {i} is not a palette')
        rgb = np.zeros((256, 3), np.uint8)
        bgr = np.frombuffer(self.data, np.uint8, count * 3, offset).reshape(-1, 3)
        rgb[start:start + count] = bgr[:, ::-1]
        rgb[255] = 255
        return rgb


def load_g1(path):
    reader = Reader(open(path, 'rb').read())
    count, size = reader.take('II')
    return Images(reader, count, size)


def _strings(reader, tables):
    for _ in range(tables):
        while reader.take('B') != 0xFF:
            reader.pos = reader.data.index(b'\0', reader.pos) + 1


def load_object(path):
    """Return (name, Images) for a ride, small scenery, wall or water object."""
    raw = open(path, 'rb').read()
    flags, name = struct.unpack_from('<I8s', raw)
    encoding, length = struct.unpack_from('<BI', raw, 16)
    reader = Reader(DECODERS[encoding](raw[21:21 + length]))
    kind = flags & 15
    if kind == OBJECT_RIDE:
        reader.skip(450)
        _strings(reader, 3)
        colours = reader.take('B')
        reader.skip(3 * (32 if colours == 255 else colours))
        for _ in range(4):
            n = reader.take('B')
            reader.skip(reader.take('H') if n == 255 else n)
    elif kind in (OBJECT_SMALL_SCENERY, OBJECT_WALL):
        has_frames = kind == OBJECT_SMALL_SCENERY and struct.unpack_from('<I', reader.data, 6)[0] & HAS_FRAME_OFFSETS
        reader.skip(28 if kind == OBJECT_SMALL_SCENERY else 14)
        _strings(reader, 1)
        reader.skip(16)
        if has_frames:
            reader.pos = reader.data.index(b'\xff', reader.pos + 1) + 1
    elif kind == OBJECT_WATER:
        reader.skip(16)
        _strings(reader, 1)
    else:
        raise ValueError(f'unsupported object type {kind}')
    count, size = reader.take('II')
    size = max(size, len(reader.data) - reader.pos - count * 16)
    return name.decode('latin1').strip(), Images(reader, count, size)


def remap_table(g1, first_colour_image, primary, secondary=None, tertiary=None):
    """Palette-index lookup for the chosen colours; colour n's table is g1 image first_colour_image + n."""
    table = np.arange(256, dtype=np.uint8)
    for colour, start in ((primary, PRIMARY), (secondary, SECONDARY), (tertiary, TERTIARY)):
        if colour is not None:
            ramp = np.frombuffer(g1.raw(first_colour_image + colour), np.uint8, REMAP_LEN, PRIMARY)
            table[start:start + REMAP_LEN] = ramp
    return table


def rgba(sprite, palette, table=None):
    idx = sprite.pixels if table is None else table[sprite.pixels]
    return np.dstack([palette[idx], np.where(sprite.mask, 255, 0).astype(np.uint8)])
