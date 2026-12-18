#!/usr/bin/env python3
"""Check patched PS2 scripts for non-ASCII text records and too-wide lines.

Usage: python3 check_scripts.py [/tmp/bfps2/patched_scripts]
"""
import glob, os, re, struct, sys

TAG_RE = re.compile(r'@(?:v[0-9A-Za-z]+|f[0-9A-Fa-f]+|n|m[0-9]+|a[0-9]*|t[0-9]+|u[0-9]+|x[0-9]+|q[0-9]+|s[0-9]+|h[0-9]+|w[0-9]+|S[0-9A-Za-z]+)')


def main(directory):
    total = 0
    non_ascii = []
    too_wide = []
    for path in sorted(glob.glob(os.path.join(directory, '*.BIN'))):
        d = open(path, 'rb').read()
        if len(d) < 16:
            continue
        cnt, bytecode_size = struct.unpack_from('<II', d, 8)
        bs = 16 + 4 * cnt
        if bs + bytecode_size != len(d):
            continue
        pos = bs
        while pos < len(d):
            if pos + 2 > len(d):
                break
            op = struct.unpack_from('<H', d, pos)[0]
            if op == 0x000b:
                if pos + 6 > len(d):
                    break
                length = struct.unpack_from('<I', d, pos + 2)[0]
                raw = d[pos + 6:pos + 6 + length - 1]
                try:
                    s = raw.decode('cp932')
                except Exception:
                    s = raw.decode('cp932', 'replace')
                total += 1
                if any(ord(c) > 127 for c in s):
                    non_ascii.append((os.path.basename(path), hex(pos), s[:80]))
                limit = 38 if '@f' in s else 43
                visible = TAG_RE.sub('', s.replace('@n', '\n'))
                for line in visible.split('\n'):
                    if len(line) > limit:
                        too_wide.append((os.path.basename(path), hex(pos), len(line), line[:80]))
                pos += 6 + length
            else:
                pos += 6
    print('Checked text records:', total)
    print('Non-ASCII text records:', len(non_ascii))
    print('Lines over width limit:', len(too_wide))
    for x in non_ascii[:10]:
        print('  NON-ASCII', x)
    for x in too_wide[:10]:
        print('  WIDE', x)
    return 1 if non_ascii or too_wide else 0


if __name__ == '__main__':
    directory = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.environ.get('BF_WORK', '/tmp'), 'bfps2', 'patched_scripts')
    raise SystemExit(main(directory))
