#!/usr/bin/env python3
"""Extract readable English text from the unpacked PC English patch scripts."""
import os
import re
import struct
import glob
from collections import Counter

WORK = os.environ.get('BF_WORK', '/tmp')
SRC = os.path.join(WORK, 'bfpc', 'bins')
OUT = os.path.join(WORK, 'bfpc', 'text')
SCRIPTS_OUT = os.path.join(OUT, 'scripts')
PS2_TSV = os.path.join(WORK, 'bfps2', 'text_out', 'scripts.tsv')

RUBY_RE = re.compile(r'@r([^@]*)@([^@]*)@')
TAG_RE = re.compile(r'@(?:v[0-9A-Za-z]+|f[0-9A-Za-z]+|[A-Za-z]+\d*)?')
ASSET_RE = re.compile(r'^[0-9A-Za-z_\-/ ]+\.(wav|bmp|bin|dat|bgn|ani|gpr|grp)$', re.I)


def clean_msg(s):
    prev = None
    while prev != s:
        prev = s
        s = RUBY_RE.sub(lambda m: '%s(%s)' % (m.group(1), m.group(2)), s)
    s = s.replace('@n', '\n')
    s = TAG_RE.sub('', s)
    return s


def is_valid_text(rawb):
    """Reject binary data, NUL bytes, invalid cp932, and control bytes."""
    if not rawb or b'\x00' in rawb:
        return False
    for b in rawb:
        if b == 0x7f or (b < 0x20 and b not in (0x09, 0x0a, 0x0d)):
            return False
    try:
        raw = rawb.decode('cp932')
    except UnicodeDecodeError:
        return False
    for ch in raw:
        cp = ord(ch)
        if 0x80 <= cp <= 0x9f:
            return False
    return True


def parse_bin(d):
    out = []
    i = 0
    n = len(d)
    while i < n - 6:
        if d[i:i + 2] == b'\x0b\x00':
            L = struct.unpack('<I', d[i + 2:i + 6])[0]
            if 1 < L < 50000 and i + 6 + L <= n and d[i + 6 + L - 1] == 0:
                rawb = d[i + 6:i + 6 + L - 1]
                if is_valid_text(rawb):
                    raw = rawb.decode('cp932')
                    out.append((i, raw, clean_msg(raw)))
                    i += 6 + L
                    continue
        i += 1
    return out


def load_ps2_counts():
    counts = {}
    if not os.path.exists(PS2_TSV):
        return counts
    for line in open(PS2_TSV, encoding='utf-8').read().splitlines()[1:]:
        cols = line.split('\t')
        if len(cols) >= 4 and cols[3] == 'text':
            counts[cols[0].lower()] = counts.get(cols[0].lower(), 0) + 1
    return counts


def load_ps2_display():
    display = {}
    if not os.path.exists(PS2_TSV):
        return display
    for line in open(PS2_TSV, encoding='utf-8').read().splitlines()[1:]:
        cols = line.split('\t')
        if len(cols) >= 4 and cols[3] == 'text' and cols[0]:
            display.setdefault(cols[0].lower(), cols[0])
    return display


def build_comparison(summary):
    ps2_counts = load_ps2_counts()
    ps2_display = load_ps2_display()
    pc_by_lower = {name.lower(): name for name in summary}
    rows = ['ps2_script\tpc_script\tps2_messages\tpc_messages\tstatus']

    # Normal scripts match by name, ignoring case. Replay files use a shift.
    normal = sorted((set(ps2_counts) | set(pc_by_lower)) - {
        n for n in list(ps2_counts) + list(pc_by_lower) if n.startswith('replay')
    })
    for key in normal:
        pc_name = pc_by_lower.get(key)
        ps2_count = ps2_counts.get(key)
        ps2_script = ps2_display.get(key, key.upper())
        if pc_name is None:
            rows.append('%s\t\t%d\t0\tPS2 only' % (ps2_script, ps2_count))
        elif ps2_count is None:
            rows.append('\t%s\t0\t%d\tPC only' % (pc_name, summary[pc_name]))
        else:
            status = 'match' if ps2_count == summary[pc_name] else 'count differs'
            rows.append('%s\t%s\t%d\t%d\t%s' % (ps2_script, pc_name, ps2_count, summary[pc_name], status))

    # PS2 Replay05..20 correspond to PC Replay01..16.
    replay_rows = []
    replay_done_ps2 = set()
    replay_done_pc = set()
    for i in range(16):
        ps2_key = 'replay%02d.bin' % (5 + i)
        pc_key = 'replay%02d.bin' % (1 + i)
        if ps2_key in ps2_counts and pc_key in pc_by_lower:
            ps2_script = ps2_display.get(ps2_key, ps2_key.upper())
            pc_name = pc_by_lower[pc_key]
            status = 'match' if ps2_counts[ps2_key] == summary[pc_name] else 'count differs'
            replay_rows.append('%s\t%s\t%d\t%d\t%s' % (
                ps2_script, pc_name, ps2_counts[ps2_key], summary[pc_name], status))
            replay_done_ps2.add(ps2_key)
            replay_done_pc.add(pc_key)
    rows.extend(replay_rows)

    # Remaining Replay entries that do not have a pair.
    for key in sorted(ps2_counts):
        if key.startswith('replay') and key not in replay_done_ps2:
            rows.append('%s\t\t%d\t0\tPS2 only' % (ps2_display.get(key, key.upper()), ps2_counts[key]))
    for name in sorted(summary):
        key = name.lower()
        if key.startswith('replay') and key not in replay_done_pc:
            rows.append('\t%s\t0\t%d\tPC only' % (name, summary[name]))
    return rows


def main():
    os.makedirs(SCRIPTS_OUT, exist_ok=True)
    for old in glob.glob(os.path.join(SCRIPTS_OUT, '*.txt')):
        os.remove(old)

    all_lines = []
    tsv = ['script\tindex\toffset\tkind\traw\tclean']
    summary = {}
    total_strings = 0
    for path in sorted(glob.glob(os.path.join(SRC, '*.bin'))):
        name = os.path.basename(path)
        msgs = parse_bin(open(path, 'rb').read())
        if not msgs:
            continue
        body = []
        ntext = 0
        for idx, (off, raw, clean) in enumerate(msgs, 1):
            is_asset = bool(ASSET_RE.match(clean.strip()))
            kind = 'asset' if is_asset else 'text'
            r = raw.replace('\\', '\\\\').replace('\t', ' ').replace('\r', ' ').replace('\n', '\\n')
            c = clean.replace('\\', '\\\\').replace('\t', ' ').replace('\r', ' ').replace('\n', '\\n')
            tsv.append('%s\t%d\t0x%06X\t%s\t%s\t%s' % (name, idx, off, kind, r, c))
            total_strings += 1
            if not is_asset:
                body.append('[%03d] 0x%06X: %s\n' % (idx, off, clean))
                ntext += 1
        if ntext:
            summary[name] = ntext
        if body:
            lines = ['# %s : %d text messages' % (name, ntext), ''] + body
            open(os.path.join(SCRIPTS_OUT, name + '.txt'), 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
            all_lines.append('===== %s =====' % name)
            all_lines.extend(body)
            all_lines.append('')
    open(os.path.join(OUT, 'scripts_all.txt'), 'w', encoding='utf-8').write('\n'.join(all_lines))
    open(os.path.join(OUT, 'scripts.tsv'), 'w', encoding='utf-8').write('\n'.join(tsv) + '\n')

    comp = build_comparison(summary)
    open(os.path.join(OUT, 'compare_counts.tsv'), 'w', encoding='utf-8').write('\n'.join(comp) + '\n')

    total_text = sum(summary.values())
    status_counts = Counter(r.split('\t')[-1] for r in comp[1:])
    diff_rows = [r.split('\t') for r in comp[1:] if r.endswith('count differs')]
    readme = [
        'Baldr Force EXE (PC, English patch) extracted text',
        '==================================================',
        '',
        'Source: /mnt/DooD/BF Release Package/BaldrForceSE/Script.pac',
        '  PAC variant 1 (LZSS): 280 files, unpacked to /tmp/bfpc/bins.',
        '  Unpacker: /tmp/bfpc/unpack_pac.py (decode bit order is LSB-first).',
        '  Text extractor: /tmp/bfpc/extract_pc_text.py',
        '',
        'Parser rule: a 0b record is accepted only when the payload has no NUL',
        'byte, decodes cleanly as cp932, and has no control bytes. This rejects',
        'binary data that looked like strings in the old extractor.',
        '',
        'scripts/',
        '  One .txt per script (e.g. ayane01.bin.txt). Each entry:',
        '    [NNN] 0xOFFSET: English text',
        '  Markup is converted: @n -> newline; @v/@f/timing tags removed.',
        '  Pure asset-name strings (e.g. 075.wav) are left out.',
        '',
        'scripts_all.txt',
        '  All English script text in one file, with ===== FILE ===== headers.',
        '',
        'scripts.tsv',
        '  Tab-separated: script, index, offset, kind (text|asset), raw, clean.',
        '  %d strings total (%d text messages).' % (total_strings, total_text),
        '',
        'compare_counts.tsv',
        '  Message counts per script: ps2_script, pc_script, ps2_messages, pc_messages, status.',
        '  PS2 Replay05..Replay20 correspond to PC Replay01..Replay16.',
        '  Status counts: ' + ', '.join('%s=%d' % (k, status_counts[k]) for k in sorted(status_counts)),
    ]
    for row in diff_rows:
        readme.append('  count differs: %s vs %s (%s vs %s)' % (row[0] or '-', row[1] or '-', row[2], row[3]))
    open(os.path.join(OUT, 'README.txt'), 'w', encoding='utf-8').write('\n'.join(readme) + '\n')

    print('PC scripts with text: %d, total text messages: %d' % (len(summary), total_text))
    print('total 0b strings:', total_strings)
    print('status counts:', dict(sorted(status_counts.items())))
    for r in diff_rows:
        print('  count differs:', r)


if __name__ == '__main__':
    main()
