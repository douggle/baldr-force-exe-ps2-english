#!/usr/bin/env python3
"""Insert PC English script text into PS2 HuneX .BIN scripts.

Keeps PS2 bytecode, text-opcode layout and label tables; replaces only the
text records whose kind is 'text' in the PS2 extraction TSV.
PS2-only extra lines are translated in /tmp/bfpc/ps2_only_translations.tsv.
"""
import csv, os, re, struct, glob, sys, json, difflib

WORK = os.environ.get('BF_WORK', '/tmp')
PS2_DIR = os.path.join(WORK, 'bfps2', 'arc', 'ALLPAC-unpacked')
PS2_TSV = os.path.join(WORK, 'bfps2', 'text_out', 'scripts.tsv')
PC_TSV = os.path.join(WORK, 'bfpc', 'text', 'scripts.tsv')
ONLY_TSV = os.path.join(WORK, 'bfpc', 'ps2_only_translations.tsv')
LEFTOVER_TSV = os.path.join(WORK, 'bfpc', 'pc_leftover_translations.tsv')
OUT_DIR = os.path.join(WORK, 'bfps2', 'patched_scripts')

CTRL_RE = re.compile(
    r'@(?:v[0-9A-Za-z]+|f[0-9A-Fa-f]+|m[0-9]+|a[0-9]*|t[0-9]+|u[0-9]+|x[0-9]+|q[0-9]+|s[0-9]+|'
    r'h[0-9]+|w[0-9]+|S[0-9A-Za-z]+)')
V_RE = re.compile(r'@v([0-9A-Za-z]+)')
RUBY_RE = re.compile(r'@r([^@]*)@([^@]*)@')
TAG_RE = re.compile(
    r'@(?:r[^@]*@[^@]*@|v[0-9A-Za-z]+|f[0-9A-Fa-f]+|n|m[0-9]+|a[0-9]*|t[0-9]+|u[0-9]+|'
    r'x[0-9]+|q[0-9]+|s[0-9]+|h[0-9]+|w[0-9]+|S[0-9A-Za-z]+)')
FACE_RE = re.compile(r'@f[0-9A-Fa-f]+')
PAGE_PREFIX_RE = re.compile(r'@(?:f[0-9A-Fa-f]+|m[0-9]+|a[0-9]*|h[0-9]+)')
WAIT_CHUNK = bytes.fromhex('0c00000000004f04010000000800')
SEP = b'\xff\xff\xff\xff'


def units_of(raw):
    units = []
    pos = 0
    for m in TAG_RE.finditer(raw):
        if m.start() > pos:
            units += [('ch', c) for c in raw[pos:m.start()]]
        units.append(('tag', m.group(0)))
        pos = m.end()
    if pos < len(raw):
        units += [('ch', c) for c in raw[pos:]]
    return units


def render_units(units):
    return ''.join(v for t, v in units)


def wrap_message(raw, maxc):
    units = units_of(raw)
    words = []
    cur = []
    for typ, val in units:
        if typ == 'tag':
            if val == '@n':
                if cur:
                    words.append(cur)
                    cur = []
            else:
                cur.append(('tag', val))
        else:
            if val in (' ', '\u3000'):
                if cur:
                    words.append(cur)
                    cur = []
            else:
                cur.append(('ch', val))
    if cur:
        words.append(cur)
    lines = []
    cur = []
    curlen = 0
    for w in words:
        wlen = sum(1 for t, v in w if t == 'ch')
        if curlen == 0:
            if wlen <= maxc:
                cur = list(w)
                curlen = wlen
            else:
                part = []
                plen = 0
                for t, v in w:
                    if t == 'tag':
                        part.append((t, v))
                        continue
                    if plen >= maxc:
                        lines.append(part)
                        part = []
                        plen = 0
                    part.append((t, v))
                    plen += 1
                cur = part
                curlen = plen
        elif curlen + 1 + wlen <= maxc:
            cur.append(('ch', ' '))
            cur.extend(w)
            curlen += 1 + wlen
        else:
            lines.append(cur)
            cur = []
            curlen = 0
            if wlen <= maxc:
                cur = list(w)
                curlen = wlen
            else:
                part = []
                plen = 0
                for t, v in w:
                    if t == 'tag':
                        part.append((t, v))
                        continue
                    if plen >= maxc:
                        lines.append(part)
                        part = []
                        plen = 0
                    part.append((t, v))
                    plen += 1
                cur = part
                curlen = plen
    if cur or not lines:
        lines.append(cur)
    return lines


def page_prefix(raw):
    units = units_of(raw)
    tags = []
    for typ, val in units:
        if typ == 'tag':
            if PAGE_PREFIX_RE.fullmatch(val):
                tags.append(val)
            continue
        break
    return ''.join(tags)


def prepare_raw(raw):
    # Leave one character of margin: a line that fills the box exactly auto-wraps
    # in the PS2 text renderer, so a following @n would add an extra blank line.
    maxc = 38 if FACE_RE.search(raw) else 43
    lines = wrap_message(raw, maxc)
    rendered = [render_units(line) for line in lines]
    if len(rendered) <= 3:
        return '@n'.join(rendered)
    npages = (len(rendered) + 2) // 3
    base, rem = divmod(len(rendered), npages)
    sizes = [base + 1] * rem + [base] * (npages - rem)
    prefix = page_prefix(raw)
    pages = []
    pos = 0
    for k, n in enumerate(sizes):
        part = rendered[pos:pos + n]
        pos += n
        s = '@n'.join(part)
        if k > 0:
            s = prefix + s
        pages.append(s)
    return pages

def load_rows(path):
    rows = list(csv.DictReader(open(path, encoding='utf-8'), delimiter='\t'))
    d = {}
    for r in rows:
        if r['kind'] != 'text':
            continue
        key = r['script'].lower()
        r['_index'] = int(r['index'])
        r['_off'] = int(r['offset'], 16)
        d.setdefault(key, []).append(r)
    for v in d.values():
        v.sort(key=lambda r: r['_off'])
    return d


def load_only():
    rows = csv.DictReader(open(ONLY_TSV, encoding='utf-8'), delimiter='\t')
    d = {}
    for r in rows:
        d[(r['script'].lower(), int(r['ps2_index']))] = r['english_raw']
    return d


def load_leftover():
    rows = csv.DictReader(open(LEFTOVER_TSV, encoding='utf-8'), delimiter='\t')
    d = {}
    for r in rows:
        d[(r['script'].lower(), int(r['index']))] = r['raw']
    return d


def pc_key_for_ps2(ps2_key):
    m = re.match(r'replay(\d+)\.bin$', ps2_key)
    if m:
        n = int(m.group(1))
        if 5 <= n <= 20:
            return 'replay%02d.bin' % (n - 4)
    return ps2_key


def reconcile_tags(pc_raw, ps2_raw):
    """Return PC raw with PS2 non-ruby control tags substituted."""
    ps2_clean = RUBY_RE.sub(lambda m: m.group(1), ps2_raw)
    tps = CTRL_RE.findall(ps2_clean)
    tpc = CTRL_RE.findall(pc_raw)
    if tps == tpc:
        return pc_raw, False
    sm = difflib.SequenceMatcher(a=tpc, b=tps, autojunk=False)
    ops = sm.get_opcodes()
    parts = []
    pos = 0
    for m in CTRL_RE.finditer(pc_raw):
        parts.append(('text', pc_raw[pos:m.start()]))
        parts.append(('tag', m.group(0)))
        pos = m.end()
    parts.append(('text', pc_raw[pos:]))
    tag_positions = [i for i, p in enumerate(parts) if p[0] == 'tag']
    for tag, i1, i2, j1, j2 in reversed(ops):
        if tag == 'equal':
            continue
        if tag == 'replace':
            for k in range(i2 - i1):
                parts[tag_positions[i1 + k]] = ('tag', tps[j1 + k])
            if j2 - j1 > i2 - i1:
                at = tag_positions[i2 - 1] + 1 if i2 > i1 else (tag_positions[i1] if i1 < len(tag_positions) else len(parts))
                parts[at:at] = [('tag', t) for t in tps[j1 + (i2 - i1):j2]]
        elif tag == 'delete':
            for k in range(i1, i2):
                parts[tag_positions[k]] = ('text', '')
        elif tag == 'insert':
            at = tag_positions[i1] if i1 < len(tag_positions) else len(parts) - 1
            parts[at:at] = [('tag', t) for t in tps[j1:j2]]
    return ''.join(p[1] for p in parts), True


def row_info(r):
    raw = r['raw']
    m = V_RE.search(raw)
    v = m.group(1) if m else None
    tags = tuple(CTRL_RE.findall(raw))
    vis = TAG_RE.sub('', RUBY_RE.sub(r'\1', raw))
    return v, tags, len(vis)


def align_rows(q, p):
    n, m = len(q), len(p)
    qi = [row_info(x) for x in q]
    pi = [row_info(x) for x in p]
    GAP = -15
    NEG = -10**9
    dp = [[NEG] * (m + 1) for _ in range(n + 1)]
    bt = [[None] * (m + 1) for _ in range(n + 1)]
    dp[0][0] = 0
    for i in range(n + 1):
        for j in range(m + 1):
            if i == 0 and j == 0:
                continue
            best = NEG
            b = None
            if i > 0 and dp[i - 1][j] + GAP > best:
                best = dp[i - 1][j] + GAP
                b = 'D'
            if j > 0 and dp[i][j - 1] + GAP > best:
                best = dp[i][j - 1] + GAP
                b = 'I'
            if i > 0 and j > 0:
                vq, tq, lq = qi[i - 1]
                vp, tp, lp = pi[j - 1]
                if vq or vp:
                    s = 200 + (10 if tq == tp else 0) if (vq and vq == vp) else NEG
                else:
                    ts = 15 if tq == tp else -3 * len(set(tq) ^ set(tp))
                    ratio = min(lq, lp) / max(lq, lp, 1)
                    s = 10 + ts + int(20 * ratio)
                if dp[i - 1][j - 1] + s > best:
                    best = dp[i - 1][j - 1] + s
                    b = 'M'
            dp[i][j] = best
            bt[i][j] = b
    i, j = n, m
    pairs = []
    oq = []
    op = []
    while i or j:
        b = bt[i][j]
        if b == 'M':
            pairs.append((i - 1, j - 1))
            i -= 1
            j -= 1
        elif b == 'D':
            oq.append(i - 1)
            i -= 1
        else:
            op.append(j - 1)
            j -= 1
    return sorted(oq), sorted(op), sorted(pairs)


def build_mapping(key, q, p, only, leftover=None):
    out = [None] * len(q)
    mapping = []
    extra_idx = []
    if key == 'title.bin':
        assert len(q) == 78 and len(p) == 81, (len(q), len(p))
        # PC has 3 extra messages at filtered positions 58,59,60
        for i in range(len(q)):
            pi = i if i < 58 else i + 3
            mapping.append((i, pi))
    elif key == 'ren30.bin':
        p = [r for r in p if r['raw'] != '<ENG']
        assert len(p) == len(q), (len(p), len(q))
        mapping = list(enumerate(range(len(q))))
    elif len(q) == len(p):
        mapping = list(enumerate(range(len(q))))
    else:
        oq, op, pairs = align_rows(q, p)
        mapping = pairs
        # Only PC-only lines allowed here are the TITLE extras (handled above) and REN30 <ENG (handled above)
        assert not op, (key, 'unexpected PC-only lines', op)
        for i in oq:
            idx = q[i]['_index']
            if (key, idx) not in only:
                raise AssertionError('missing PS2-only translation for %s[%d]: %r' % (key, idx, q[i]['raw']))
            out[i] = only[(key, idx)]
            extra_idx.append(i)
    tag_fixed = 0
    for i, pi in mapping:
        pc_raw = p[pi]['raw']
        if leftover and (p[pi]['script'].lower(), p[pi]['_index']) in leftover:
            pc_raw = leftover[(p[pi]['script'].lower(), p[pi]['_index'])]
        raw, changed = reconcile_tags(pc_raw, q[i]['raw'])
        out[i] = prepare_raw(raw)
        if changed:
            tag_fixed += 1
    for i in extra_idx:
        out[i] = prepare_raw(out[i])
    assert all(x is not None for x in out), key
    return out, tag_fixed, extra_idx


def read_record(d, off, expected_raw=None):
    assert d[off:off + 2] == b'\x0b\x00', (hex(off), d[off:off + 8].hex())
    L = struct.unpack_from('<I', d, off + 2)[0]
    rawb = d[off + 6:off + 6 + L - 1]
    assert d[off + 6 + L - 1] == 0
    raw = rawb.decode('cp932')
    if expected_raw is not None and raw != expected_raw:
        print('WARN raw mismatch at 0x%x: tsv=%r file=%r' % (off, expected_raw[:40], raw[:40]), file=sys.stderr)
    return L, raw


def make_record(raw):
    nb = raw.encode('cp932')
    newL = len(nb) + 1
    return b'\x0b\x00' + struct.pack('<I', newL) + nb + b'\x00'


def patch_script(path, q, new_raws, report, keep_len=False):
    d = open(path, 'rb').read()
    cnt, bytecode_size = struct.unpack_from('<II', d, 8)
    bs = 16 + 4 * cnt
    assert bs + bytecode_size == len(d), (path, bs, bytecode_size, len(d))
    # Find absolute bytecode-offset branches (opcodes 0x0005 and 0x0006).
    branches = []
    ins = []
    pos = bs
    while pos < len(d):
        op = struct.unpack_from('<H', d, pos)[0]
        if op == 0x000b:
            L = struct.unpack_from('<I', d, pos + 2)[0]
            assert L >= 1 and pos + 6 + L <= len(d) and d[pos + 6 + L - 1] == 0, (path, hex(pos), L)
            end = pos + 6 + L
        else:
            assert pos + 6 <= len(d), (path, hex(pos))
            v = struct.unpack_from('<I', d, pos + 2)[0]
            if op in (0x0005, 0x0006):
                assert bs <= bs + v < len(d), (path, 'branch out of range', hex(pos), hex(v))
                branches.append((pos, bs + v))
            end = pos + 6
        ins.append((pos, op, end))
        pos = end
    off_to_idx = {p: i for i, (p, op, e) in enumerate(ins)}
    old_offs = [r['_off'] for r in q]
    recs = []
    splits = 0
    for r, new_raw in zip(q, new_raws):
        off = r['_off']
        L, old_raw = read_record(d, off, r['raw'])
        old_total = 6 + L
        if keep_len:
            # TITLE.BIN: keep every record and chunk size identical, pad with spaces.
            raw = new_raw if isinstance(new_raw, str) else new_raw[0]
            nb = raw.encode('cp932')
            if len(nb) > L - 1:
                nb = old_raw.encode('cp932')
            nb = nb + b' ' * (L - 1 - len(nb))
            recs.append((off, off + old_total, b'\x0b\x00' + struct.pack('<I', L) + nb + b'\x00', old_raw, r['_index']))
            continue
        pages = new_raw if isinstance(new_raw, list) else [new_raw]
        if len(pages) == 1:
            recs.append((off, off + old_total, make_record(pages[0]), old_raw, r['_index']))
            continue
        # Duplicate this text-display command only: its push args, text, call and 0x0008 terminator.
        idx = off_to_idx[off]
        j = idx - 1
        while j >= 0 and ins[j][1] == 0x000c:
            j -= 1
        cs = ins[j + 1][0]
        call_idx = idx + 1
        assert call_idx < len(ins) and ins[call_idx][0] == off + old_total, (path, r['_index'])
        assert ins[call_idx][1] in (0x0453, 0x0454, 0x0457, 0x045a, 0x0418), (os.path.basename(path), r['_index'], hex(ins[call_idx][1]))
        ce = ins[call_idx][2]
        if call_idx + 1 < len(ins) and ins[call_idx + 1][1] == 0x0008:
            ce = ins[call_idx + 1][2]
        assert cs >= bs and ce <= len(d) and cs <= off < off + old_total <= ce
        for other in old_offs:
            assert not (cs <= other < ce and other != off), ('split inside multi-text chunk', os.path.basename(path), r['_index'], hex(other))
        prefix = d[cs:off]
        suffix = d[off + old_total:ce]
        parts = [prefix + make_record(pg) + suffix for pg in pages]
        recs.append((cs, ce, b''.join(parts), old_raw, r['_index']))
        splits += len(pages) - 1
    recs.sort()
    for a, b in zip(recs, recs[1:]):
        assert a[1] <= b[0], ('overlap', hex(a[0]), hex(b[0]))
    buf = bytearray(d[:bs])
    pos = bs
    deltas = []
    for start, end, newbytes, old_raw, idx in recs:
        assert start >= pos
        buf += d[pos:start]
        buf += newbytes
        deltas.append((start, end, len(newbytes) - (end - start)))
        pos = end
    buf += d[pos:]

    def shift_for(target):
        s = 0
        for a, b, delta in deltas:
            if b <= target:
                s += delta
            elif a < target:
                raise AssertionError('label target 0x%x inside text record 0x%x-0x%x' % (target, a, b))
        return s

    fixed = 0
    for i in range(cnt):
        v = struct.unpack_from('<I', d, 16 + 4 * i)[0]
        if v == 0xffffffff:
            continue
        target = bs + v
        if target > len(d):
            print('WARN table target out of range', path, i, hex(v), file=sys.stderr)
            continue
        nv = v + shift_for(target)
        struct.pack_into('<I', buf, 16 + 4 * i, nv)
        fixed += 1
    def map_pos(old):
        s = 0
        for a, b, delta in deltas:
            if b <= old:
                s += delta
            elif a < old < b:
                raise AssertionError('branch position inside replaced range 0x%x' % old)
        return old + s

    for off, target in branches:
        noff = map_pos(off)
        ntarget = map_pos(target)
        assert struct.unpack_from('<H', buf, noff)[0] in (0x0005, 0x0006)
        struct.pack_into('<I', buf, noff + 2, ntarget - bs)
    struct.pack_into('<I', buf, 12, len(buf) - bs)
    out = bytes(buf)
    for off, target in branches:
        noff = map_pos(off)
        ntarget = map_pos(target)
        if d[target:target + 6] != out[ntarget:ntarget + 6]:
            print('WARN branch target content changed', os.path.basename(path), hex(off), hex(target), hex(ntarget), file=sys.stderr)
    for i in range(cnt):
        v = struct.unpack_from('<I', d, 16 + 4 * i)[0]
        if v == 0xffffffff:
            continue
        target = bs + v
        nv = struct.unpack_from('<I', out, 16 + 4 * i)[0]
        nt = bs + nv
        if d[target:target + 8] != out[nt:nt + 8]:
            print('WARN label content changed', os.path.basename(path), i, hex(v), hex(nv), file=sys.stderr)
    report.append({
        'script': os.path.basename(path), 'old_size': len(d), 'new_size': len(out),
        'delta': len(out) - len(d), 'texts': len(recs), 'splits': splits, 'branches_fixed': len(branches), 'labels_fixed': fixed,
    })
    return out


def main():
    ps2 = load_rows(PS2_TSV)
    pc = load_rows(PC_TSV)
    only = load_only()
    leftover = load_leftover()
    os.makedirs(OUT_DIR, exist_ok=True)
    for f in glob.glob(os.path.join(OUT_DIR, '*.BIN')):
        os.remove(f)
    report = []
    missing = []
    tag_total = 0
    extras_used = 0
    for key in sorted(ps2):
        pkey = pc_key_for_ps2(key)
        if pkey not in pc:
            missing.append((key, pkey))
            continue
        q = ps2[key]
        new_raws, tag_fixed, extra_idx = build_mapping(key, q, pc[pkey], only, leftover)
        tag_total += tag_fixed
        extras_used += len(extra_idx)
        path = os.path.join(PS2_DIR, q[0]['script'])
        out = patch_script(path, q, new_raws, report)
        open(os.path.join(OUT_DIR, os.path.basename(path)), 'wb').write(out)
    json.dump(report, open(os.path.join(WORK, 'bfps2', 'port_report.json'), 'w'), indent=1)
    print('Patched scripts:', len(report), 'missing PC:', missing)
    print('Tag-reconciled messages:', tag_total, 'PS2-only translated lines used:', extras_used)
    print('Old total bytes:', sum(r['old_size'] for r in report), 'new:', sum(r['new_size'] for r in report))
    print('Grew:', sum(1 for r in report if r['delta'] > 0), 'shrank:', sum(1 for r in report if r['delta'] < 0), 'same:', sum(1 for r in report if r['delta'] == 0))
    print('Largest growth:', sorted(report, key=lambda r: -r['delta'])[:8])
    print('Largest shrink:', sorted(report, key=lambda r: r['delta'])[:5])
    print('Split extra pages:', sum(r['splits'] for r in report))


if __name__ == '__main__':
    main()
