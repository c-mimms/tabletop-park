"""Round-trip synthetic files through the reader, once per compression type."""
import os, struct, tempfile
import numpy as np
import rct2

rng = np.random.default_rng(1)


def encode_rle(b):
    return b''.join(bytes([len(b[i:i + 128]) - 1]) + b[i:i + 128] for i in range(0, len(b), 128))


def encode_rle_runs(b):
    out, i = b'', 0
    while i < len(b):
        n = 1
        while i + n < len(b) and n < 125 and b[i + n] == b[i]:
            n += 1
        out += bytes([257 - n, b[i]]) if n > 1 else bytes([0, b[i]])
        i += n
    return out


def encode_repeat(b):
    out, i = bytearray(), 0
    while i < len(b):
        best = (0, 0)
        for off in range(1, min(32, i) + 1):
            n = 0
            while n < min(8, off) and i + n < len(b) and b[i - off + n] == b[i + n]:
                n += 1
            best = max(best, (n, off))
        if best[0] > 1:
            out.append(((32 - best[1]) << 3) | (best[0] - 1)); i += best[0]
        else:
            out += bytes([0xFF, b[i]]); i += 1
    return bytes(out)


def encode_rotate(b):
    out, c = bytearray(), 1
    for v in b:
        out.append(((v << c) | (v >> (8 - c))) & 255); c = (c + 2) % 8
    return bytes(out)


def sprite_rle(px, mask):
    rows = []
    for r in range(px.shape[0]):
        runs, x = [], 0
        while x < px.shape[1]:
            if mask[r, x]:
                e = x
                while e < px.shape[1] and mask[r, e] and e - x < 127:
                    e += 1
                runs.append((x, px[r, x:e].tobytes())); x = e
            else:
                x += 1
        runs = runs or [(0, b'')]
        rows.append(b''.join(bytes([len(d) | (128 if k == len(runs) - 1 else 0), s]) + d for k, (s, d) in enumerate(runs)))
    table, pos = b'', 2 * len(rows)
    for row in rows:
        table += struct.pack('<H', pos); pos += len(row)
    return table + b''.join(rows)


truth, headers, blob = [], b'', b''
for k in range(12):
    h, w = rng.integers(3, 60, 2) if k != 5 else (40, 200)
    px = rng.integers(1, 255, (h, w)).astype(np.uint8)
    mask = rng.random((h, w)) < .6
    mask[0] = False
    px[~mask] = 0
    x, y = (int(v) for v in rng.integers(-90, 90, 2))
    data, flags = (sprite_rle(px, mask), 5) if k % 3 else (px.tobytes(), 1)
    headers += struct.pack('<IhhhhHH', len(blob), w, h, x, y, flags, 0)
    blob += data
    truth.append((px, mask, x, y))
bgr = rng.integers(0, 255, (236, 3)).astype(np.uint8)
headers += struct.pack('<IhhhhHH', len(blob), 236, 0, 10, 0, 8, 0)
blob += bgr.tobytes()
table = struct.pack('<II', 13, len(blob)) + headers + blob

strings = b'\x00Wheel\x00\x01Roue\x00\xff'
ride = bytes(450) + strings * 3 + bytes([2]) + bytes(6) + bytes([3, 1, 2, 3]) + b'\xff' + struct.pack('<H', 300) + bytes(300) + b'\0\0' + table
water = bytes(16) + strings + table


def check(images):
    assert len(images) == 13
    for i, (px, mask, x, y) in enumerate(truth):
        s = images.sprite(i)
        assert (s.x, s.y) == (x, y) and (s.mask == mask).all() and (s.pixels == px).all(), i
    assert (images.palette(12)[10:246] == bgr[:, ::-1]).all()


with tempfile.TemporaryDirectory() as d:
    path = os.path.join(d, 'T.DAT')
    encoders = {'plain': (0, bytes), 'rle': (1, encode_rle), 'rle runs': (1, encode_rle_runs),
                'rle+repeat': (2, lambda b: encode_rle(encode_repeat(b))), 'rotate': (3, encode_rotate)}
    for label, (code, enc) in encoders.items():
        for kind, body in ((0, ride), (9, water)):
            packed = enc(body)
            open(path, 'wb').write(struct.pack('<I8sIBI', 0x80 | kind, b'TEST    ', 0, code, len(packed)) + packed)
            name, images = rct2.load_object(path)
            assert name == 'TEST'
            check(images)
        print('ok', label)
    open(path, 'wb').write(table)
    check(rct2.load_g1(path))
    print('ok g1')
