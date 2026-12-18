#!/usr/bin/env python3
"""Unpack a Baldr Force EXE (PC) PAC variant 1 archive.

Usage: python3 unpack_pac.py <input.pac> <output_dir>
"""
import os, struct, sys

WINDOW = 4096
MAX_MATCH = 18
THRESHOLD = 2


def lzss_decode(src, dec_len):
    window = bytearray(WINDOW)
    win_idx = WINDOW - MAX_MATCH
    out = bytearray()
    si = 0
    n = len(src)
    while si < n and len(out) < dec_len:
        flags = src[si]; si += 1
        for bit in range(0, 8):
            if len(out) >= dec_len:
                break
            if (flags >> bit) & 1:
                if si >= n:
                    return bytes(out)
                b = src[si]; si += 1
                out.append(b)
                window[win_idx] = b
                win_idx = (win_idx + 1) & (WINDOW - 1)
            else:
                if si + 1 >= n:
                    return bytes(out)
                pos = src[si]; ln = src[si + 1]; si += 2
                pos |= (ln >> 4) << 8
                ln = (ln & 0x0f) + THRESHOLD + 1
                for i in range(ln):
                    if len(out) >= dec_len:
                        break
                    b = window[(pos + i) & (WINDOW - 1)]
                    out.append(b)
                    window[win_idx] = b
                    win_idx = (win_idx + 1) & (WINDOW - 1)
    return bytes(out)


def unpack_pac(pac, out_dir):
    d = open(pac, 'rb').read()
    assert d[:3] == b'PAC', 'not a PAC file'
    count, variant = struct.unpack('<II', d[4:12])
    assert variant == 1, ('unsupported PAC variant', variant)
    os.makedirs(out_dir, exist_ok=True)
    entries = []
    for i in range(count):
        off = 12 + i * 76
        name = d[off:off + 64].split(b'\x00', 1)[0].decode('cp932')
        offset, dec_len, enc_len = struct.unpack('<III', d[off + 64:off + 76])
        entries.append((name, offset, dec_len, enc_len))
    for idx, (name, offset, dec_len, enc_len) in enumerate(entries):
        raw = d[offset:offset + enc_len]
        if enc_len != dec_len:
            raw = lzss_decode(raw, dec_len)
        else:
            raw = raw[:dec_len]
        path = os.path.join(out_dir, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, 'wb').write(raw)
    print('Unpacked', len(entries), 'files from', pac, 'to', out_dir)


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('Usage: python3 unpack_pac.py <input.pac> <output_dir>')
    unpack_pac(sys.argv[1], sys.argv[2])
