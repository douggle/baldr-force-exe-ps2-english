#!/usr/bin/env python3
"""Extract ALLPAC.HED/MRG entries to a flat directory.

Usage: python3 extract_allpac.py <iso_dir> <output_dir>
"""
import os, struct, sys


def parse_hed(hed, idx):
    b = hed[idx * 8:idx * 8 + 8]
    ofs_low, ofs_high, size_sect, size_low = struct.unpack('<HHHH', b)
    off = 0x800 * (ofs_low | ((ofs_high & 0xF000) << 4))
    rsize = 0x800 * size_sect
    size = rsize if size_low == 0 else (size_low | ((0x800 * (size_sect - 1)) & 0xFFFF0000))
    return off, size, rsize


def main(iso_dir, out_dir):
    hed = open(os.path.join(iso_dir, 'ALLPAC.HED'), 'rb').read()
    nam = open(os.path.join(iso_dir, 'ALLPAC.NAM'), 'rb').read()
    mrg = open(os.path.join(iso_dir, 'ALLPAC.MRG'), 'rb').read()
    os.makedirs(out_dir, exist_ok=True)
    count = 0
    for i in range(len(nam) // 32):
        name = nam[i * 32:(i + 1) * 32].split(b'\x00', 1)[0].decode('cp932')
        if not name:
            continue
        off, size, rsize = parse_hed(hed, i)
        if off + size > len(mrg):
            print('Skip out-of-range entry:', name, i, off, size)
            continue
        open(os.path.join(out_dir, name), 'wb').write(mrg[off:off + size])
        count += 1
    print('Extracted', count, 'entries to', out_dir)


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('Usage: python3 extract_allpac.py <iso_dir> <output_dir>')
    main(sys.argv[1], sys.argv[2])
