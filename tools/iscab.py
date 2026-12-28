"""List or extract files from an InstallShield 6+ cabinet: iscab.py DIR REGEX [OUT]. Checks each file's MD5."""
import hashlib, os, re, struct, sys, zlib

SPLIT, OBFUSCATED, COMPRESSED, INVALID = 1, 2, 4, 8


def text(buf, pos):
    return buf[pos:buf.index(b'\0', pos)].decode('latin1')


def entries(folder):
    hdr = open(os.path.join(folder, 'data1.hdr'), 'rb').read()
    magic, version, _, desc, _ = struct.unpack_from('<4sIIII', hdr)
    if magic != b'ISc(':
        raise SystemExit('not an InstallShield header')
    major = (version >> 12) & 15 if version >> 24 == 1 else (version & 0xFFFF) // 100
    if not 6 <= major < 17:
        raise SystemExit(f'unsupported InstallShield version {major}')
    table = desc + struct.unpack_from('<I', hdr, desc + 0xC)[0]
    dirs = struct.unpack_from('<I', hdr, desc + 0x1C)[0]
    files, table2 = struct.unpack_from('<II', hdr, desc + 0x28)
    names = [text(hdr, table + o) for o in struct.unpack_from(f'<{dirs}I', hdr, table)]
    for i in range(files):
        f = struct.unpack_from('<HQQQ16s16xIH12xIIBH', hdr, table + table2 + i * 0x57)
        flags, size, packed, offset, md5, name, folder_index, _, _, _, volume = f
        if flags & INVALID or not offset:
            continue
        path = names[folder_index] + '\\' + text(hdr, table + name)
        yield dict(path=path, flags=flags, size=size, packed=packed, offset=offset, md5=md5, volume=volume)


def extract(folder, e):
    if e['flags'] & (SPLIT | OBFUSCATED):
        raise SystemExit(f"{e['path']}: split or obfuscated files are not supported")
    with open(os.path.join(folder, f"data{e['volume']}.cab"), 'rb') as f:
        f.seek(e['offset'])
        data = f.read(e['packed'] if e['flags'] & COMPRESSED else e['size'])
    if e['flags'] & COMPRESSED:
        out, pos = bytearray(), 0
        while pos < len(data):
            n = struct.unpack_from('<H', data, pos)[0]
            out += zlib.decompressobj(-15).decompress(data[pos + 2:pos + 2 + n])
            pos += 2 + n
        data = bytes(out)
    if len(data) != e['size'] or hashlib.md5(data).digest() != e['md5']:
        raise SystemExit(f"{e['path']}: size or MD5 mismatch")
    return data


if __name__ == '__main__':
    folder, pattern, out = sys.argv[1], re.compile(sys.argv[2], re.I), sys.argv[3] if len(sys.argv) > 3 else None
    found = [e for e in entries(folder) if pattern.search(e['path'])]
    for e in found:
        note = ''
        if out:
            target = os.path.join(out, re.split(r'[\\/]', e['path'])[-1])
            with open(target, 'xb') as f:
                f.write(extract(folder, e))
            note = 'MD5 ok -> ' + target
        print(e['size'], f"vol{e['volume']} flags{e['flags']}", e['path'], note)
    print(len(found), 'matches')
