#!/usr/bin/env python3
"""Extract readable Shift-JIS text from Baldr Force EXE (PS2) .BIN scripts and .DAT tables."""
import os, re, struct, glob

WORK = os.environ.get('BF_WORK', '/tmp')
SRC = os.path.join(WORK, 'bfps2', 'arc', 'ALLPAC-unpacked')
OUT = os.path.join(WORK, 'bfps2', 'text_out')
OS = os.path.join(OUT, 'scripts')
OT = os.path.join(OUT, 'tables')
for d in (OS, OT):
    os.makedirs(d, exist_ok=True)

RUBY_RE = re.compile(r'@r([^@]*)@([^@]*)@')
TAG_RE = re.compile(r'@(?:v[0-9A-Za-z]+|f[0-9A-Za-z]+|[A-Za-z]+\d*)?')


def decode_sjis(b):
    for enc in ('cp932', 'shift_jis'):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            pass
    return b.decode('cp932', 'replace')


def clean_msg(s):
    # @rBASE@RUBY@ -> BASE(RUBY)
    prev = None
    while prev != s:
        prev = s
        s = RUBY_RE.sub(lambda m: '%s(%s)' % (m.group(1), m.group(2)), s)
    s = s.replace('@n', '\n')
    s = TAG_RE.sub('', s)
    return s


def parse_bin(d):
    """Return list of (offset, raw_text, clean_text) for opcode 0x000b length-prefixed strings."""
    out = []
    i = 0
    n = len(d)
    while i < n - 6:
        if d[i:i + 2] == b'\x0b\x00':
            L = struct.unpack('<I', d[i + 2:i + 6])[0]
            if 1 < L < 50000 and i + 6 + L <= n and d[i + 6 + L - 1] == 0:
                rawb = d[i + 6:i + 6 + L - 1]
                try:
                    raw = rawb.decode('cp932')
                except UnicodeDecodeError:
                    i += 1
                    continue
                out.append((i, raw, clean_msg(raw)))
                i += 6 + L
                continue
        i += 1
    return out


def extract_scripts():
    all_lines = []
    tsv = ['script\tindex\toffset\tkind\traw\tclean']
    asset_re = re.compile(r'^[0-9A-Za-z_\-/ ]+\.(wav|bmp|bin|dat|bgn|ani|gpr|grp)$', re.I)
    summary = []
    for path in sorted(glob.glob(os.path.join(SRC, '*.BIN'))):
        name = os.path.basename(path)
        msgs = parse_bin(open(path, 'rb').read())
        if not msgs:
            continue
        summary.append((name, len(msgs)))
        lines = []
        body = []
        for idx, (off, raw, clean) in enumerate(msgs, 1):
            is_asset = bool(asset_re.match(clean.strip()))
            kind = 'asset' if is_asset else 'text'
            r = raw.replace('\\', '\\\\').replace('\t', ' ').replace('\r', ' ').replace('\n', '\\n')
            c = clean.replace('\\', '\\\\').replace('\t', ' ').replace('\r', ' ').replace('\n', '\\n')
            tsv.append('%s\t%d\t0x%06X\t%s\t%s\t%s' % (name, idx, off, kind, r, c))
            if not is_asset:
                body.append('[%03d] 0x%06X: %s\n' % (idx, off, clean))
        if body:
            lines = ['# %s : %d text messages' % (name, len(body)), ''] + body
            open(os.path.join(OS, name + '.txt'), 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
            all_lines.append('===== %s =====' % name)
            for entry in body:
                all_lines.append(entry.replace('[', '[', 1))
            all_lines.append('')
    open(os.path.join(OUT, 'scripts_all.txt'), 'w', encoding='utf-8').write('\n'.join(all_lines))
    open(os.path.join(OUT, 'scripts.tsv'), 'w', encoding='utf-8').write('\n'.join(tsv) + '\n')
    return summary


def field(d, start, length):
    b = d[start:start + length]
    b = b.split(b'\x00', 1)[0]
    b = b.rstrip(b'\xff ')
    if not b:
        return ''
    return decode_sjis(b).replace('@n', '\n').strip()


def write_table(fname, text):
    open(os.path.join(OT, fname + '.txt'), 'w', encoding='utf-8').write(text)


def extract_tables():
    report = []

    def src(f):
        return open(os.path.join(SRC, f), 'rb').read()

    # EQUIPMENTINFO*.DAT : 85 records x 240, description text at +0
    for f in sorted(glob.glob(os.path.join(SRC, 'EQUIPMENTINFO*.DAT'))):
        d = open(f, 'rb').read()
        rs = 240
        lines = ['# %s : description text, %d records of %d bytes' % (os.path.basename(f), len(d) // rs, rs), '']
        for r in range(len(d) // rs):
            t = field(d, r * rs, rs)
            if t:
                lines.append('[%03d] %s' % (r + 1, t.replace('\n', ' ')))
        write_table(os.path.basename(f), '\n'.join(lines) + '\n')
        report.append((os.path.basename(f), len(d) // rs))

    # ITEMINFO.DAT : 50 records x 292 : name +4 (32), desc +36 (256)
    d = src('ITEMINFO.DAT'); rs = 292
    lines = ['# ITEMINFO.DAT : %d records of %d bytes' % (len(d) // rs, rs), '']
    for r in range(len(d) // rs):
        b = r * rs
        nm = field(d, b + 4, 32)
        ds = field(d, b + 36, 256)
        lines.append('[%03d] %s' % (r + 1, nm))
        if ds:
            lines.append('      %s' % ds.replace('\n', ' '))
        lines.append('')
    write_table('ITEMINFO.DAT', '\n'.join(lines) + '\n')
    report.append(('ITEMINFO.DAT', len(d) // rs))

    # FLOWINFO.DAT : 326 records x 168 : text at +8 (160)
    d = src('FLOWINFO.DAT'); rs = 168
    lines = ['# FLOWINFO.DAT : %d records of %d bytes, story flow text at +8' % (len(d) // rs, rs), '']
    for r in range(len(d) // rs):
        t = field(d, r * rs + 8, 160)
        if t:
            lines.append('[%03d] %s' % (r + 1, t.replace('\n', ' ')))
    write_table('FLOWINFO.DAT', '\n'.join(lines) + '\n')
    report.append(('FLOWINFO.DAT', len(d) // rs))

    # CHAPTERFLOWINFO.DAT : 62 records x 156 : fields at +4,+0x24,+0x44,+0x64 (32 each)
    d = src('CHAPTERFLOWINFO.DAT'); rs = 156
    lines = ['# CHAPTERFLOWINFO.DAT : %d records of %d bytes : id | label | title | subtitle/ruby' % (len(d) // rs, rs), '']
    for r in range(len(d) // rs):
        b = r * rs
        fs = [field(d, b + o, 32) for o in (4, 0x24, 0x44, 0x64)]
        if any(fs):
            lines.append('[%03d] %s' % (r + 1, ' | '.join(fs)))
    write_table('CHAPTERFLOWINFO.DAT', '\n'.join(lines) + '\n')
    report.append(('CHAPTERFLOWINFO.DAT', len(d) // rs))

    # SCENEINFO.DAT : 41 records x 272 : text at +0x10 (256)
    d = src('SCENEINFO.DAT'); rs = 272
    lines = ['# SCENEINFO.DAT : %d records of %d bytes, title at +0x10' % (len(d) // rs, rs), '']
    for r in range(len(d) // rs):
        t = field(d, r * rs + 0x10, 256)
        if t:
            lines.append('[%03d] %s' % (r + 1, t.replace('\n', ' ')))
    write_table('SCENEINFO.DAT', '\n'.join(lines) + '\n')
    report.append(('SCENEINFO.DAT', len(d) // rs))

    # BGMINFO.DAT : 30 records x 68 : title at +0
    d = src('BGMINFO.DAT'); rs = 68
    lines = ['# BGMINFO.DAT : %d records of %d bytes' % (len(d) // rs, rs), '']
    for r in range(len(d) // rs):
        t = field(d, r * rs, rs)
        if t:
            lines.append('[%03d] %s' % (r + 1, t.replace('\n', ' ')))
    write_table('BGMINFO.DAT', '\n'.join(lines) + '\n')
    report.append(('BGMINFO.DAT', len(d) // rs))

    # REPLAYINFO.DAT : 24 records x 128 : file (+0, 32) + title (+0x20, 32)
    d = src('REPLAYINFO.DAT'); rs = 128
    lines = ['# REPLAYINFO.DAT : %d records of %d bytes : file | title' % (len(d) // rs, rs), '']
    for r in range(len(d) // rs):
        b = r * rs
        fn = field(d, b, 32)
        tt = field(d, b + 0x20, 32)
        if fn or tt:
            lines.append('[%03d] %s | %s' % (r + 1, fn, tt))
    write_table('REPLAYINFO.DAT', '\n'.join(lines) + '\n')
    report.append(('REPLAYINFO.DAT', len(d) // rs))

    # FLGINFO.DAT : 60 records x 128 : text at +0
    d = src('FLGINFO.DAT'); rs = 128
    lines = ['# FLGINFO.DAT : %d records of %d bytes, flag description at +0' % (len(d) // rs, rs), '']
    for r in range(len(d) // rs):
        t = field(d, r * rs, 128)
        if t:
            lines.append('[%03d] %s' % (r + 1, t.replace('\n', ' ')))
    write_table('FLGINFO.DAT', '\n'.join(lines) + '\n')
    report.append(('FLGINFO.DAT', len(d) // rs))

    # DATABASEINFO.DAT : 17 records x 4116 : name +4 (16), 4 blocks of 1024 at +0x14
    d = src('DATABASEINFO.DAT'); rs = 4116
    lines = ['# DATABASEINFO.DAT : %d records of %d bytes : database entries' % (len(d) // rs, rs), '']
    for r in range(len(d) // rs):
        b = r * rs
        nm = field(d, b + 4, 16)
        lines.append('===== [%03d] %s =====' % (r + 1, nm))
        for k in range(4):
            t = field(d, b + 0x14 + k * 1024, 1024)
            if t:
                lines.append(t)
                lines.append('')
    write_table('DATABASEINFO.DAT', '\n'.join(lines) + '\n')
    report.append(('DATABASEINFO.DAT', len(d) // rs))

    # TAMA.DAT / NEKO_TAMA.DAT : weapon names (cp932 string followed by 00 CC)
    for f in ('TAMA.DAT', 'NEKO_TAMA.DAT'):
        d = src(f)
        names = []
        i = 0
        while i < len(d) - 2:
            c = d[i]
            if (0x81 <= c <= 0x9f or 0xe0 <= c <= 0xef) and 0x40 <= d[i + 1] <= 0xfc:
                j = i
                ok = True
                while j < len(d) - 1:
                    cj = d[j]
                    if (0x81 <= cj <= 0x9f or 0xe0 <= cj <= 0xef) and 0x40 <= d[j + 1] <= 0xfc:
                        j += 2
                    elif 0x20 <= cj <= 0x7e:
                        j += 1
                    else:
                        break
                if j < len(d) - 2 and d[j] == 0 and d[j + 1] == 0xcc and 2 <= j - i <= 40:
                    try:
                        s = d[i:j].decode('cp932')
                        if not any(ch == s[0] for ch in s) or len(set(s)) > 1:
                            names.append((i, s))
                    except UnicodeDecodeError:
                        pass
                i = j if j > i else i + 1
            else:
                i += 1
        lines = ['# %s : %d weapon/technique name strings' % (f, len(names)), '']
        for k, (off, s) in enumerate(names, 1):
            lines.append('[%03d] 0x%06X: %s' % (k, off, s))
        write_table(f, '\n'.join(lines) + '\n')
        report.append((f, len(names)))

    # filename lists: voice name tables, SCRIPTINFO, VISUALINFO
    for f in sorted(os.listdir(SRC)):
        if not f.upper().endswith('.DAT'):
            continue
        if f in ('BGMINFO.DAT', 'REPLAYINFO.DAT', 'FLGINFO.DAT', 'CHAPTERFLOWINFO.DAT',
                 'SCENEINFO.DAT', 'ITEMINFO.DAT', 'FLOWINFO.DAT', 'DATABASEINFO.DAT',
                 'TAMA.DAT', 'NEKO_TAMA.DAT') or f.startswith('EQUIPMENTINFO'):
            continue
        d = src(f)
        # grab NUL-terminated printable strings (names / filenames)
        strs = []
        for m in re.finditer(rb'[ -~]{3,}\x00', d):
            s = m.group()[:-1].decode('ascii')
            if s.lower().endswith(('.wav', '.bin', '.bmp', '.gpr', '.grp', '.ani')):
                strs.append((m.start(), s))
        if strs:
            lines = ['# %s : %d asset name strings' % (f, len(strs)), '']
            for off, s in strs:
                lines.append('0x%06X: %s' % (off, s))
            write_table(f, '\n'.join(lines) + '\n')
            report.append((f, len(strs)))
    return report


def main():
    s = extract_scripts()
    print('Scripts with text: %d, total messages: %d' % (len(s), sum(n for _, n in s)))
    r = extract_tables()
    print('Tables written: %d' % len(r))
    for f, n in r:
        print('  %-24s %d entries' % (f, n))


if __name__ == '__main__':
    main()
