#!/usr/bin/env python3
"""Patch English UI strings into SLPM_659.04 in place.

Reads translations/executable_strings.tsv (offset, byte length, Japanese,
English). English text must fit the original zero-padded string slot.
Writes the patched executable to bfps2/patched/SLPM_659.04.
"""
import os, sys

WORK = os.environ.get('BF_WORK', '/tmp')
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TSV = os.path.join(REPO, 'translations', 'executable_strings.tsv')
SRC = os.path.join(WORK, 'bfps2', 'iso', 'SLPM_659.04')
OUT = os.path.join(WORK, 'bfps2', 'patched', 'SLPM_659.04')
# The ISO directory entry gives this exact size; the extraction has 41 extra bytes.
REAL_SIZE = 2923776
# Enemy profiles: rows 400-757, one group of 3-5 rows per profile.
# English line 1 goes in the group's first row. Line 2 goes in the next row.
PROFILE_FIRST = 400
PROFILE_LAST = 757
PROFILE_MAX_LINE = 35
PROFILE_MIN_ROWS = 3
PROFILE_MAX_ROWS = 5


def check_profiles(texts):
    """Warn about profile lines that are too long or in the wrong row.

    texts maps row id -> English text (empty string when the row is unused).
    Returns the number of warnings.
    """
    warnings = 0
    en = {i: t for i, t in texts.items()
          if PROFILE_FIRST <= i <= PROFILE_LAST and t}
    for i in sorted(en):
        if len(en[i]) > PROFILE_MAX_LINE:
            print(f'WARNING: enemy profile row {i} is {len(en[i])} characters '
                  f'(max {PROFILE_MAX_LINE}): {en[i]!r}', file=sys.stderr)
            warnings += 1
    # A second line must sit in row id+1, so no row may hold a third line.
    for i in sorted(en):
        if (i - 1) in en and (i - 2) in en:
            print(f'WARNING: enemy profile row {i} holds a third English line: '
                  f'{en[i]!r}', file=sys.stderr)
            warnings += 1
    # Start of a profile = a row with English text and no English in row id-1.
    # Profile starts must be 3-5 rows apart (the size of one profile group).
    starts = [i for i in sorted(en) if (i - 1) not in en]
    prev = None
    for s in starts:
        if prev is None:
            if s != PROFILE_FIRST:
                print(f'WARNING: first enemy profile starts at row {s}, expected '
                      f'row {PROFILE_FIRST}: {en[s]!r}', file=sys.stderr)
                warnings += 1
        else:
            size = s - prev
            if not PROFILE_MIN_ROWS <= size <= PROFILE_MAX_ROWS:
                print(f'WARNING: enemy profile row {s} starts {size} rows after '
                      f'row {prev} (expected {PROFILE_MIN_ROWS}-'
                      f'{PROFILE_MAX_ROWS}); line 2 is probably in the wrong '
                      f'row: {en[s]!r}', file=sys.stderr)
                warnings += 1
        prev = s
    if prev is not None:
        size = PROFILE_LAST + 1 - prev
        if not PROFILE_MIN_ROWS <= size <= PROFILE_MAX_ROWS:
            print(f'WARNING: last enemy profile starts at row {prev}, '
                  f'{size} rows before row {PROFILE_LAST + 1} (expected '
                  f'{PROFILE_MIN_ROWS}-{PROFILE_MAX_ROWS})', file=sys.stderr)
            warnings += 1
    if not starts:
        print('WARNING: no enemy profile rows found', file=sys.stderr)
        warnings += 1
    return warnings


def main():
    data = bytearray(open(SRC, 'rb').read()[:REAL_SIZE])
    rows = []
    for line in open(TSV, encoding='utf-8'):
        line = line.rstrip('\n')
        if not line or line.startswith('#'):
            continue
        parts = line.split('\t')
        if len(parts) < 5:
            continue
        rows.append((int(parts[0]), int(parts[1], 16), int(parts[2]), parts[3], parts[4]))
    check_profiles({rid: en for rid, _, _, _, en in rows})
    for rid, off, orig_len, jp, en in rows:
        old = data[off:off + orig_len]
        try:
            decoded = old.decode('cp932')
        except Exception:
            decoded = ''
        if decoded.strip(' \u3000') != jp.strip(' \u3000'):
            raise SystemExit(f'Source mismatch at {off:#x}: {decoded!r} != {jp!r}')
        b = en.encode('ascii')
        # Find the next non-zero byte after the original string; that is the slot end.
        slot_end = off + orig_len
        while slot_end < len(data) and data[slot_end] == 0:
            slot_end += 1
        if len(b) + 1 > slot_end - off and len(b) > orig_len:
            raise SystemExit(f'Text too long at {off:#x}: {en!r}')
        # Keep trailing bytes up to the slot end zero.
        write_end = max(orig_len, len(b) + 1)
        if write_end > slot_end - off:
            raise SystemExit(f'Text overruns next string at {off:#x}: {en!r}')
        data[off:off + write_end] = b + b'\0' * (write_end - len(b))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, 'wb').write(data)
    print('Wrote', OUT, len(data), 'bytes; patched', len(rows), 'strings')


if __name__ == '__main__':
    main()
