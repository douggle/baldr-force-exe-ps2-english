#!/usr/bin/env python3
"""Repack patched scripts and patched interface data into ALLPAC.MRG/HED."""
import struct, os, glob, json

WORK = os.environ.get('BF_WORK', '/tmp')
ISO = os.path.join(WORK, 'bfps2', 'iso')
OUT = os.path.join(WORK, 'bfps2', 'patched')
UNPACKED = os.path.join(WORK, 'bfps2', 'arc', 'ALLPAC-unpacked')
os.makedirs(OUT, exist_ok=True)
hed = bytearray(open(f'{ISO}/ALLPAC.HED', 'rb').read())
nam = open(f'{ISO}/ALLPAC.NAM', 'rb').read()
mrg = bytearray(open(f'{ISO}/ALLPAC.MRG', 'rb').read())

name_to_idx = {}
for i in range(len(nam) // 32):
    s = nam[i * 32:(i + 1) * 32].split(b'\0', 1)[0]
    if s:
        name_to_idx.setdefault(s.decode('cp932'), i)


def parse_hed(i):
    b = hed[i * 8:i * 8 + 8]
    ofs_low, ofs_high, size_sect, size_low = struct.unpack('<HHHH', b)
    off = 0x800 * (ofs_low | ((ofs_high & 0xF000) << 4))
    rsize = 0x800 * size_sect
    size = rsize if size_low == 0 else (size_low | ((0x800 * (size_sect - 1)) & 0xFFFF0000))
    return b, off, size, rsize


changes = []
targets = sorted(glob.glob(os.path.join(WORK, 'bfps2', 'patched_scripts', '*.BIN'))) + sorted(glob.glob(os.path.join(WORK, 'bfps2', 'patched_data', '*')))
for path in targets:
    name = os.path.basename(path)
    idx = name_to_idx[name]
    b, off, size, rsize = parse_hed(idx)
    new = open(path, 'rb').read()
    assert len(new) <= rsize, (name, len(new), rsize)
    old = open(os.path.join(UNPACKED, name), 'rb').read()
    assert len(old) == size and mrg[off:off + size] == old, (name, idx, off, size)
    mrg[off:off + len(new)] = new
    start = off + len(new)
    end = off + rsize
    if start < end:
        pad = bytearray(end - start)
        for p in range(start, end):
            if p % 16 == 0:
                pad[p - start] = 0x0C
        mrg[start:end] = pad
    ofs_low, ofs_high, size_sect, size_low = struct.unpack('<HHHH', b)
    size_low_new = len(new) & 0xFFFF
    size_sect_new = len(new) // 0x800 if size_low_new == 0 else len(new) // 0x800 + 1
    assert size_sect_new <= size_sect
    struct.pack_into('<HHHH', hed, idx * 8, ofs_low, ofs_high, size_sect_new, size_low_new)
    changes.append({'name': name, 'idx': idx, 'offset': off, 'old_size': len(old), 'new_size': len(new), 'rsize': rsize})

open(f'{OUT}/ALLPAC.HED', 'wb').write(hed)
open(f'{OUT}/ALLPAC.MRG', 'wb').write(mrg)
json.dump(changes, open(os.path.join(WORK, 'bfps2', 'repack_changes.json'), 'w'), indent=1)
print('Repacked', len(changes), 'files; HED', len(hed), 'MRG', len(mrg))
print('Largest used slots:', sorted(changes, key=lambda c: -(c['new_size'] - c['old_size']))[:3])
