#!/usr/bin/env python3
"""Translate PS2 UI textures with PC English assets.

- CONFIG.BMP: replace the Japanese voice-list names with English names.
- SOUNDMODE.BMP: convert PC SoundMode.bmp to the PS2 mrgd00 texture format.
- EQUIPMENT.BMP: copy the PC English status labels (ARMED, LOCK, IN DEV, DECODED).
- SKILLUP.BMP, SKILLUN.BMP: copy the PC English suspend label and message.
- TITLE_MEN3.BMP, TITLE_MEN4.BMP: draw BALDR NEKO FORCE in the last menu row.
- OAYANE.BMP ... OTSUKINA.BMP: replace the Japanese present messages with English.

Reads from BF_WORK (default /tmp):
  bfps2/arc/ALLPAC-unpacked/*.BMP
  bfpc/bmp_adv/SoundMode.bmp, Equipment.bmp, SkillUp.bmp
  bfpc/config_names.tsv, gift_messages.tsv
Writes:
  bfps2/patched_data/CONFIG.BMP, SOUNDMODE.BMP, EQUIPMENT.BMP,
  SKILLUP.BMP, SKILLUN.BMP, TITLE_MEN3.BMP, TITLE_MEN4.BMP, O*.BMP
"""
import os, struct

WORK = os.environ.get('BF_WORK', '/tmp')
PS2_DIR = os.path.join(WORK, 'bfps2', 'arc', 'ALLPAC-unpacked')
PC_BMP_DIR = os.path.join(WORK, 'bfpc', 'bmp_adv')
NAMES_TSV = os.path.join(WORK, 'bfpc', 'config_names.tsv')
OUT_DIR = os.path.join(WORK, 'bfps2', 'patched_data')

FONT = {
    ' ': ['00000'] * 7,
    'A': ['01110', '10001', '10001', '11111', '10001', '10001', '10001'],
    'B': ['11110', '10001', '10001', '11110', '10001', '10001', '11110'],
    'C': ['01111', '10000', '10000', '10000', '10000', '10000', '01111'],
    'D': ['11110', '10001', '10001', '10001', '10001', '10001', '11110'],
    'E': ['11111', '10000', '10000', '11110', '10000', '10000', '11111'],
    'F': ['11111', '10000', '10000', '11110', '10000', '10000', '10000'],
    'G': ['01111', '10000', '10000', '10111', '10001', '10001', '01111'],
    'H': ['10001', '10001', '10001', '11111', '10001', '10001', '10001'],
    'I': ['11111', '00100', '00100', '00100', '00100', '00100', '11111'],
    'J': ['00111', '00010', '00010', '00010', '00010', '10010', '01100'],
    'K': ['10001', '10010', '10100', '11000', '10100', '10010', '10001'],
    'L': ['10000', '10000', '10000', '10000', '10000', '10000', '11111'],
    'M': ['10001', '11011', '10101', '10101', '10001', '10001', '10001'],
    'N': ['10001', '11001', '10101', '10011', '10001', '10001', '10001'],
    'O': ['01110', '10001', '10001', '10001', '10001', '10001', '01110'],
    'P': ['11110', '10001', '10001', '11110', '10000', '10000', '10000'],
    'Q': ['01110', '10001', '10001', '10001', '10101', '10010', '01101'],
    'R': ['11110', '10001', '10001', '11110', '10100', '10010', '10001'],
    'S': ['01111', '10000', '10000', '01110', '00001', '00001', '11110'],
    'T': ['11111', '00100', '00100', '00100', '00100', '00100', '00100'],
    'U': ['10001', '10001', '10001', '10001', '10001', '10001', '01110'],
    'V': ['10001', '10001', '10001', '10001', '10001', '01010', '00100'],
    'W': ['10001', '10001', '10001', '10101', '10101', '11011', '10001'],
    'X': ['10001', '10001', '01010', '00100', '01010', '10001', '10001'],
    'Y': ['10001', '10001', '01010', '00100', '00100', '00100', '00100'],
    'Z': ['11111', '00001', '00010', '00100', '01000', '10000', '11111'],
    "'": ['00000', '00110', '00110', '01100', '00000', '00000', '00000'],
}


def decompress_mzx(blob):
    if len(blob) < 8 or blob[:4] != b'MZX0':
        raise ValueError('not MZX0')
    expected = struct.unpack_from('<I', blob, 4)[0]
    src = blob[8:]
    pos = 0
    out = bytearray()
    ring = [b'\0\0'] * 64
    ring_pos = 0
    clear_count = 0
    last = b'\0\0'
    while len(out) < expected and pos < len(src):
        if clear_count <= 0:
            clear_count = 0x1000
            last = b'\0\0'
        flag = src[pos]
        pos += 1
        kind = flag & 3
        length = flag // 4 + 1
        clear_count -= 1 if kind == 2 else length
        if kind == 0:
            out.extend(last * length)
        elif kind == 1:
            distance = 2 * (src[pos] + 1)
            pos += 1
            for _ in range(length):
                at = len(out) - distance
                last = bytes(out[at:at + 2])
                out.extend(last)
        elif kind == 2:
            last = ring[flag // 4]
            out.extend(last)
        else:
            for _ in range(length):
                pair = src[pos:pos + 2]
                pos += 2
                if len(pair) != 2:
                    raise ValueError('truncated MZX')
                last = pair
                ring[ring_pos] = pair
                ring_pos = (ring_pos + 1) % 64
                out.extend(pair)
    res = bytes(out[:expected])
    if len(res) != expected:
        raise ValueError('MZX length mismatch')
    return res


def compress_mzx(data):
    out = bytearray(b'MZX0' + struct.pack('<I', len(data)))
    pos = 0
    while len(data) - pos >= 128:
        out.append(0xFF)
        out.extend(data[pos:pos + 128])
        pos += 128
    rem = len(data) - pos
    if rem >= 2:
        pairs = rem // 2
        out.append(((pairs - 1) << 2) | 3)
        out.extend(data[pos:pos + 2 * pairs])
        pos += 2 * pairs
    if pos < len(data):
        out.append(0x03)
        out.append(data[pos])
        out.append(0)
    return bytes(out)


def compress_mzx(data):
    """Compress data to MZX0. Uses the same 2-byte pair stream as the
    game's decoder: literal pairs and 512-byte back-references."""
    expected = len(data)
    if expected & 1:
        data = data + b'\0'
    n = len(data) // 2
    out = bytearray(b'MZX0' + struct.pack('<I', expected))
    if n == 0:
        return bytes(out)
    # Rolling look-up table of 4-byte (two-pair) keys to recent pair positions.
    table = {}
    ZERO = b'\0\0'
    ring = [ZERO] * 64
    ring_pos = 0
    def key_at(i):
        return data[i * 2:i * 2 + 4]
    def add(i):
        k = key_at(i)
        lst = table.get(k)
        if lst is None:
            table[k] = [i]
        else:
            lst.append(i)
            if len(lst) > 256:
                del lst[0]
    # Seed the first position.
    add(0)
    i = 0
    literal_start = 0
    literal_count = 0
    last_zero = True
    def flush_literals():
        nonlocal literal_start, literal_count, last_zero, ring_pos
        while literal_count > 0:
            take = min(64, literal_count)
            out.append(((take - 1) << 2) | 3)
            out.extend(data[literal_start * 2:(literal_start + take) * 2])
            for q in range(literal_start, literal_start + take):
                ring[ring_pos] = data[q * 2:q * 2 + 2]
                ring_pos = (ring_pos + 1) % 64
            last_pair = data[(literal_start + take - 1) * 2:(literal_start + take) * 2]
            last_zero = (last_pair == ZERO)
            literal_start += take
            literal_count -= take
    while i < n:
        # Runs of zero pairs are cheapest with kind 0 (repeat last pair).
        if data[i * 2:i * 2 + 2] == ZERO:
            z = 0
            while i + z < n and data[(i + z) * 2:(i + z) * 2 + 2] == ZERO:
                z += 1
            if z >= 2 or (z == 1 and last_zero):
                flush_literals()
                z0 = z
                if not last_zero:
                    # The literal zero pair consumes the first pair of the run.
                    out.append(0x03)
                    out.extend(ZERO)
                    ring[ring_pos] = ZERO
                    ring_pos = (ring_pos + 1) % 64
                    last_zero = True
                    z -= 1
                rem = z
                while rem > 0:
                    take = min(64, rem)
                    out.append((take - 1) << 2)
                    rem -= take
                for k in range(i, min(n - 1, i + z0)):
                    add(k)
                i += z0
                continue
        best_len = 0
        best_dist = 0
        if i + 1 < n:
            cands = table.get(key_at(i), ())
            for j in reversed(cands):
                dist = i - j
                if dist <= 0 or dist > 256:
                    continue
                maxlen = min(64, n - i)
                length = 0
                while length < maxlen and data[(j + length) * 2:(j + length) * 2 + 2] == data[(i + length) * 2:(i + length) * 2 + 2]:
                    length += 1
                if length > best_len or (length == best_len and dist < best_dist):
                    best_len = length
                    best_dist = dist
        if best_len >= 2:
            flush_literals()
            out.append(((best_len - 1) << 2) | 1)
            out.append(best_dist - 1)
            last_zero = (data[(i + best_len - 1) * 2:(i + best_len - 1) * 2 + 2] == ZERO)
            # Feed every position in the match into the hash table.
            for k in range(i, min(n - 1, i + best_len)):
                add(k)
            i += best_len
            continue
        # A single pair that is in the literal ring costs one byte (kind 2).
        # Pending literals will be flushed first, so simulate their ring updates.
        pair = data[i * 2:i * 2 + 2]
        if literal_count:
            tmp_ring = ring[:]
            tmp_pos = ring_pos
            for q in range(literal_start, literal_start + literal_count):
                tmp_ring[tmp_pos] = data[q * 2:q * 2 + 2]
                tmp_pos = (tmp_pos + 1) % 64
        else:
            tmp_ring = ring
        ring_idx = -1
        for ri in range(64):
            if tmp_ring[ri] == pair:
                ring_idx = ri
                break
        if ring_idx >= 0:
            flush_literals()
            out.append((ring_idx << 2) | 2)
            last_zero = (pair == ZERO)
            if i + 1 < n:
                add(i)
            i += 1
            continue
        if True:
            if literal_count == 0:
                literal_start = i
            literal_count += 1
            if i + 1 < n:
                add(i)
            i += 1
            if literal_count == 64:
                flush_literals()
    flush_literals()
    return bytes(out)


def compress_mzx_dp(data):
    """Optimal-parse MZX0 compressor for 2-byte pair streams."""
    expected = len(data)
    if expected & 1:
        data = data + b'\0'
    n = len(data) // 2
    out = bytearray(b'MZX0' + struct.pack('<I', expected))
    if n == 0:
        return bytes(out)
    ZERO = b'\0\0'
    pairs = [data[i * 2:i * 2 + 2] for i in range(n)]
    # Find the longest back-reference (up to 64 pairs, 256-pair window) at each position.
    match_len = [0] * n
    match_dist = [0] * n
    table = {}
    for i in range(n):
        if i + 1 < n:
            key = data[i * 2:i * 2 + 4]
            lst = table.get(key)
            if lst:
                best_l = 0
                best_d = 0
                for j in reversed(lst):
                    d = i - j
                    if d > 256:
                        break
                    if d <= 0:
                        continue
                    lim = min(64, n - i)
                    l = 0
                    while l < lim and data[(j + l) * 2:(j + l) * 2 + 2] == data[(i + l) * 2:(i + l) * 2 + 2]:
                        l += 1
                    if l > best_l or (l == best_l and d < best_d):
                        best_l = l
                        best_d = d
                if best_l >= 2:
                    match_len[i] = best_l
                    match_dist[i] = best_d
            table.setdefault(key, []).append(i)
            if len(table[key]) > 256:
                del table[key][0]
    # DP over pair positions. Token costs: literal run 1+2*k, back-ref 2, zero-run 1.
    INF = 1 << 30
    dp = [INF] * (n + 1)
    prev = [-1] * (n + 1)
    # kind: 0 literal, 1 backref, 2 zero-run; param: length (or dist for backref)
    pkind = [0] * (n + 1)
    pparam = [0] * (n + 1)
    dp[0] = 0
    # Sliding minimum of dp[i]-2*i over the last 64 positions for literal runs.
    from collections import deque
    litq = deque()  # (index, dp[i]-2*i)
    litq.append((0, 0))
    for i in range(1, n + 1):
        # Literal run ending at i, starting at j in [i-64, i-1].
        while litq and litq[0][0] < i - 64:
            litq.popleft()
        if litq:
            j, val = litq[0]
            cost = 1 + 2 * i + val
            if cost < dp[i]:
                dp[i] = cost
                prev[i] = j
                pkind[i] = 0
                pparam[i] = i - j
        # Back-reference starting at i (ends at i + len).
        ml = match_len[i] if i < n else 0
        if ml >= 2:
            # Try all lengths from 2 to ml; same cost, but shorter may align better.
            end = min(n, i + 64)
            sw = data[(i + ml - 1) * 2:(i + ml - 1) * 2 + 2] == ZERO
            for k in range(2, ml + 1):
                t = i + k
                if dp[i] + 2 < dp[t]:
                    dp[t] = dp[i] + 2
                    prev[t] = i
                    pkind[t] = 1
                    pparam[t] = match_dist[i]
        # Zero run starting at i, if the previous decoded pair is zero.
        if i < n and pairs[i] == ZERO and (i == 0 or pairs[i - 1] == ZERO):
            z = 0
            while i + z < n and pairs[i + z] == ZERO and z < 64:
                z += 1
            t = i + z
            if dp[i] + 1 < dp[t]:
                dp[t] = dp[i] + 1
                prev[t] = i
                pkind[t] = 2
                pparam[t] = z
        # Push this position for future literal-run transitions.
        v = dp[i] - 2 * i
        while litq and litq[-1][1] >= v:
            litq.pop()
        litq.append((i, v))
    # Reconstruct tokens.
    toks = []
    pos = n
    while pos > 0:
        p = prev[pos]
        toks.append((p, pos - p, pkind[pos], pparam[pos]))
        pos = p
    toks.reverse()
    for start, length, kind, param in toks:
        if kind == 0:
            out.append(((length - 1) << 2) | 3)
            out.extend(data[start * 2:(start + length) * 2])
        elif kind == 1:
            out.append(((length - 1) << 2) | 1)
            out.append(param - 1)
        else:
            out.append(((length - 1) << 2) | 0)
    return bytes(out)


def parse_sections(d):
    if d[:6] != b'mrgd00':
        raise ValueError('not mrgd00')
    cnt = struct.unpack_from('<H', d, 6)[0]
    start = 8 + cnt * 8
    secs = []
    for i in range(cnt):
        sector, offset, sectors, length = struct.unpack_from('<HHHH', d, 8 + i * 8)
        at = start + sector * 2048 + offset
        size = ((sectors * 2048) & ~65535) | length
        if size > sectors * 2048:
            size -= 65536
        secs.append(d[at:at + size])
    return secs


def build_mrgd(sections):
    count = len(sections)
    payload = bytearray()
    desc = bytearray()
    rel = 0
    for sec in sections:
        pad = (-rel) % 8
        if pad:
            payload.extend(b'\0' * pad)
            rel += pad
        sector, offset = divmod(rel, 2048)
        length = len(sec)
        if length >= 65536:
            raise ValueError('section too large for simple builder')
        sectors = max(1, (offset + length + 2047) // 2048)
        if sectors >= 32:
            raise ValueError('section descriptor needs high-size encoding')
        desc.extend(struct.pack('<HHHH', sector, offset, sectors, length))
        payload.extend(sec)
        rel += length
    return b'mrgd00' + struct.pack('<H', count) + bytes(desc) + bytes(payload)


def decode_tiles(path):
    d = open(path, 'rb').read()
    secs = parse_sections(d)
    w, h, tw, th, gw, gh, codec, flags = struct.unpack_from('<8H', secs[0], 0)
    modes = list(secs[0][16 + 1024:])
    W = gw * tw
    Hh = gh * th
    img = bytearray(W * Hh)
    for i in range(gw * gh):
        raw = decompress_mzx(secs[1 + i])
        if len(raw) != tw * th:
            raise ValueError('bad tile size')
        base_x = (i % gw) * tw
        base_y = (i // gw) * th
        for y in range(th):
            dst = (base_y + y) * W + base_x
            img[dst:dst + tw] = raw[y * tw:(y + 1) * tw]
    return secs[0], img, W, Hh, tw, th, gw, gh, modes


def split_tiles(img, W, tw, th, gw, gh):
    tiles = []
    for i in range(gw * gh):
        base_x = (i % gw) * tw
        base_y = (i // gw) * th
        tile = bytearray()
        for y in range(th):
            start = (base_y + y) * W + base_x
            tile.extend(img[start:start + tw])
        tiles.append(bytes(tile))
    return tiles


def draw_text(img, W, x, y, text, color):
    cx = x
    for ch in text:
        glyph = FONT[ch]
        if ch != ' ':
            for ry, row in enumerate(glyph):
                for rx, bit in enumerate(row):
                    if bit == '1':
                        img[(y + ry * 2) * W + cx + rx] = color
                        img[(y + ry * 2 + 1) * W + cx + rx] = color
        cx += 7 if ch != ' ' else 4


def port_config():
    orig_header, img, W, Hh, tw, th, gw, gh, modes = decode_tiles(os.path.join(PS2_DIR, 'CONFIG.BMP'))
    pal = orig_header[16:16 + 1024]
    white = None
    for i in range(256):
        r, g, b, a = pal[i * 4:i * 4 + 4]
        if r >= 250 and g >= 250 and b >= 250 and a >= 127:
            white = i
            break
    if white is None:
        raise ValueError('no white palette entry in CONFIG.BMP')
    # Clear the old Japanese voice-name rows.
    for y in range(400, 494):
        start = y * W
        img[start:start + W] = b'\0' * W
    for line in open(NAMES_TSV, encoding='utf-8'):
        line = line.strip('\n')
        if not line or line.startswith('#'):
            continue
        parts = line.split('\t')
        if len(parts) < 5:
            continue
        row, y, x, jp, en = parts[0], int(parts[1]), int(parts[2]), parts[3], parts[4]
        draw_text(img, W, x, y, en, white)
    tiles = split_tiles(img, W, tw, th, gw, gh)
    sections = [orig_header] + [compress_mzx(t) for t in tiles]
    out = build_mrgd(sections)
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, 'CONFIG.BMP')
    open(path, 'wb').write(out)
    print('Wrote', path, len(out), 'bytes')


def read_bmp_rgb(path):
    d = open(path, 'rb').read()
    if d[:2] != b'BM':
        raise ValueError('not BMP: ' + path)
    off = struct.unpack_from('<I', d, 10)[0]
    w, h = struct.unpack_from('<ii', d, 18)
    bpp = struct.unpack_from('<H', d, 28)[0]
    comp = struct.unpack_from('<I', d, 30)[0]
    if bpp != 24 or comp != 0 or h <= 0:
        raise ValueError('unsupported BMP format')
    stride = ((w * 3 + 3) // 4) * 4
    def get(x, y):
        i = off + (h - 1 - y) * stride + x * 3
        b, g, r = d[i], d[i + 1], d[i + 2]
        return r, g, b
    return w, h, get


def port_soundmode():
    orig_header, _, _, _, _, _, gw, gh, modes = decode_tiles(os.path.join(PS2_DIR, 'SOUNDMODE.BMP'))
    fields = struct.unpack_from('<8H', orig_header, 0)
    w, h, tw, th, gw, gh2, codec, flags = fields
    pc_w, pc_h, get = read_bmp_rgb(os.path.join(PC_BMP_DIR, 'SoundMode.bmp'))
    if (pc_w, pc_h) != (w, h):
        raise ValueError(('SoundMode size mismatch', pc_w, pc_h, w, h))
    pal = bytearray(1024)
    # index 0 = transparent black; index 1 = opaque black; 2..255 = RGB332 colors
    pal[4:8] = bytes((0, 0, 0, 0x7F))
    for v in range(2, 256):
        r3 = (v >> 5) & 7
        g3 = (v >> 2) & 7
        b2 = v & 3
        r = (r3 * 255) // 7
        g = (g3 * 255) // 7
        b = (b2 * 255) // 3
        pal[v * 4:v * 4 + 4] = bytes((r, g, b, 0x7F))
    def map_px(r, g, b):
        if r == 0 and g == 0 and b == 0:
            return 0
        v = ((r >> 5) << 5) | ((g >> 5) << 2) | (b >> 6)
        return v if v >= 2 else 1
    W = gw * tw
    Hh = gh * th
    img = bytearray(W * Hh)
    for y in range(h):
        for x in range(w):
            img[y * W + x] = map_px(*get(x, y))
    tiles = split_tiles(img, W, tw, th, gw, gh)
    for i in range(gw * gh):
        if i < len(modes) and modes[i] == 0:
            tiles[i] = bytes(tw * th)
    section0 = struct.pack('<8H', *fields) + bytes(pal) + bytes(modes)
    sections = [section0] + [compress_mzx(t) for t in tiles]
    out = build_mrgd(sections)
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, 'SOUNDMODE.BMP')
    open(path, 'wb').write(out)
    print('Wrote', path, len(out), 'bytes')



TITLE_NEKO_EN = 'BALDR NEKO FORCE'


def palette_colors(pal):
    return [(pal[i * 4], pal[i * 4 + 1], pal[i * 4 + 2], pal[i * 4 + 3])
            for i in range(len(pal) // 4)]


def nearest_color_index(pal, rgb, opaque_only=True):
    colors = palette_colors(pal)
    best_i = 0
    best_d = 1 << 30
    br, bg, bb = rgb
    for i, (r, g, b, a) in enumerate(colors):
        if opaque_only and a == 0:
            continue
        d = (r - br) ** 2 + (g - bg) ** 2 + (b - bb) ** 2
        if d < best_d:
            best_d = d
            best_i = i
    return best_i


def decode_texture(path):
    d = open(path, 'rb').read()
    secs = parse_sections(d)
    fields = struct.unpack_from('<8H', secs[0], 0)
    w, h, tw, th, gw, gh, codec, flags = fields
    nt = gw * gh
    rem = len(secs[0]) - 16 - nt
    if rem < 0 or rem % 4:
        raise ValueError(('bad texture header', path, len(secs[0]), nt))
    P = rem // 4
    if P < 1 or P > 256:
        raise ValueError(('bad palette size', path, P))
    pal = bytes(secs[0][16:16 + P * 4])
    modes = list(secs[0][16 + P * 4:])
    W = gw * tw
    H = gh * th
    img = bytearray(W * H)
    bpp = None
    for i in range(nt):
        mode = modes[i] if i < len(modes) else 1
        if mode == 0:
            continue
        raw = decompress_mzx(secs[1 + i])
        if len(raw) == tw * th:
            b = 8
        elif len(raw) == tw * th // 2:
            b = 4
        else:
            raise ValueError(('bad tile size', path, i, len(raw), tw, th))
        if bpp is None:
            bpp = b
        base_x = (i % gw) * tw
        base_y = (i // gw) * th
        if b == 8:
            for y in range(th):
                dst = (base_y + y) * W + base_x
                img[dst:dst + tw] = raw[y * tw:(y + 1) * tw]
        else:
            half = tw // 2
            for y in range(th):
                row = raw[y * half:(y + 1) * half]
                dst = (base_y + y) * W + base_x
                for k, bv in enumerate(row):
                    img[dst + 2 * k] = bv & 15
                    img[dst + 2 * k + 1] = bv >> 4
    if bpp is None:
        bpp = 8
    return {'fields': fields, 'pal': pal, 'modes': modes, 'bpp': bpp,
            'gw': gw, 'gh': gh, 'tw': tw, 'th': th, 'nt': nt,
            'W': W, 'H': H, 'img': img, 'secs': secs}


def encode_texture(tex, img=None):
    fields = tex['fields']
    pal = tex['pal']
    modes = tex['modes']
    tw, th = tex['tw'], tex['th']
    gw, gh = tex['gw'], tex['gh']
    W = tex['W']
    bpp = tex['bpp']
    img = tex['img'] if img is None else img
    sections = [struct.pack('<8H', *fields) + pal + bytes(modes)]
    orig_secs = tex.get('secs')
    for i in range(tex['nt']):
        mode = modes[i] if i < len(modes) else 1
        base_x = (i % gw) * tw
        base_y = (i // gw) * th
        if bpp == 8:
            tile = bytearray(tw * th)
            if mode != 0:
                for y in range(th):
                    src = (base_y + y) * W + base_x
                    tile[y * tw:(y + 1) * tw] = img[src:src + tw]
        else:
            tile = bytearray(tw * th // 2)
            if mode != 0:
                for y in range(th):
                    src = (base_y + y) * W + base_x
                    off = y * (tw // 2)
                    for k in range(tw // 2):
                        lo = img[src + 2 * k] & 15
                        hi = img[src + 2 * k + 1] & 15
                        tile[off + k] = lo | (hi << 4)
        tile = bytes(tile)
        # Keep the original compressed bytes when this tile did not change.
        if orig_secs is not None and i + 1 < len(orig_secs):
            try:
                if decompress_mzx(orig_secs[i + 1]) == tile:
                    sections.append(orig_secs[i + 1])
                    continue
            except Exception:
                pass
        sections.append(compress_mzx(tile))
    return build_mrgd(sections)


def write_patched_texture(name, data):
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, name)
    open(path, 'wb').write(data)
    print('Wrote', path, len(data), 'bytes')


def port_equipment():
    tex = decode_texture(os.path.join(PS2_DIR, 'EQUIPMENT.BMP'))
    pal = tex['pal']
    img = tex['img']
    W = tex['W']
    pc_w, pc_h, get = read_bmp_rgb(os.path.join(PC_BMP_DIR, 'Equipment.bmp'))
    if (pc_w, pc_h) != (tex['fields'][0], tex['fields'][1]):
        raise ValueError(('Equipment size mismatch', pc_w, pc_h, tex['fields'][:2]))
    # Clear the four Japanese status-label rows (keep MASTER!).
    for y in range(8, 96):
        base = y * W
        for x in range(322, 395):
            img[base + x] = 0
    cache = {}
    for y in range(8, 96):
        base = y * W
        for x in range(322, 395):
            r, g, b = get(x, y)
            if r == 0 and g == 0 and b == 0:
                continue
            key = (r, g, b)
            idx = cache.get(key)
            if idx is None:
                idx = nearest_color_index(pal, key)
                cache[key] = idx
            img[base + x] = idx
    write_patched_texture('EQUIPMENT.BMP', encode_texture(tex, img))


def port_skill(name):
    tex = decode_texture(os.path.join(PS2_DIR, name))
    pal = tex['pal']
    img = tex['img']
    W = tex['W']
    pc_w, pc_h, get = read_bmp_rgb(os.path.join(PC_BMP_DIR, 'SkillUp.bmp'))
    if (pc_w, pc_h) != (tex['fields'][0], tex['fields'][1]):
        raise ValueError(('SkillUp size mismatch', pc_w, pc_h, tex['fields'][:2]))
    # Message box interior: find the box fill and text colours from the PS2 image.
    counts = {}
    for y in range(630, 694):
        base = y * W
        for x in range(40, 354):
            idx = img[base + x]
            counts[idx] = counts.get(idx, 0) + 1
    top = sorted(counts.items(), key=lambda kv: -kv[1])
    fill_idx = top[0][0]
    bright_idx = top[1][0]
    # Copy the English message text from PC SkillUp.bmp.
    for y in range(630, 694):
        base = y * W
        for x in range(40, 354):
            r, g, b = get(x, y)
            img[base + x] = bright_idx if (r > 180 and g > 180 and b > 180) else fill_idx

    # Suspend label: keep the PS2 START badge, replace the Japanese text with
    # the PC English SUSPEND word.
    colors = palette_colors(pal)
    bg_idx = img[430 * W + 470]
    badge_end = 369
    for y in range(418, 453):
        base = y * W
        for x in range(370, 413):
            r, g, b, a = colors[img[base + x]]
            if r + g + b > 40:
                if x > badge_end:
                    badge_end = x
    # Colours of the Japanese text (ignoring the background).
    label_counts = {}
    for y in range(420, 453):
        base = y * W
        for x in range(badge_end + 1, 471):
            idx = img[base + x]
            if idx == bg_idx:
                continue
            label_counts[idx] = label_counts.get(idx, 0) + 1
    label_top = sorted(label_counts.items(), key=lambda kv: -kv[1])[:2]
    if len(label_top) < 2:
        raise ValueError(('cannot find skill label colours', name))
    c0, c1 = label_top[0][0], label_top[1][0]
    r0, g0, b0, _ = colors[c0]
    r1, g1, b1, _ = colors[c1]
    if r0 + g0 + b0 >= r1 + g1 + b1:
        lbl_bright, lbl_outline = c0, c1
    else:
        lbl_bright, lbl_outline = c1, c0
    # Clear the Japanese label.
    for y in range(418, 453):
        base = y * W
        for x in range(badge_end + 1, 471):
            img[base + x] = bg_idx
    # Extract SUSPEND from PC SkillUp.bmp (x=408..452, y=431..440).
    pts = []
    min_x = 10 ** 9
    for y in range(425, 446):
        for x in range(405, 466):
            r, g, b = get(x, y)
            if r > 180 and g > 180 and b > 180:
                pts.append((y, x))
                if x < min_x:
                    min_x = x
    target_x = badge_end + 3
    dx = target_x - min_x
    fill_set = set((y, x + dx) for y, x in pts)
    outline_set = set(fill_set)
    for y, x in fill_set:
        outline_set.add((y - 1, x))
        outline_set.add((y + 1, x))
        outline_set.add((y, x - 1))
        outline_set.add((y, x + 1))
    for y, x in outline_set:
        img[y * W + x] = lbl_outline
    for y, x in fill_set:
        img[y * W + x] = lbl_bright
    write_patched_texture(name, encode_texture(tex, img))


def _title_fill_mask(tex, row, xoff=0, ybase=0):
    colors = palette_colors(tex['pal'])
    W = tex['W']
    m = [[False] * 160 for _ in range(24)]
    for y in range(24):
        base = (ybase + row * 32 + y) * W + xoff
        for x in range(160):
            idx = tex['img'][base + x]
            r, g, b, a = colors[idx]
            mx = max(r, g, b)
            mn = min(r, g, b)
            if mx - mn < 14 and mx > 100:
                m[y][x] = True
    return m


def _title_extract_glyphs(src2, src3):
    rows = [('NEWGAME', 0), ('LOADGAME', 1), ('TIME ATTACK', 2), ('CG MODE', 4),
            ('SOUND MODE', 5), ('CONFIG', 6), ('EXIT GAME', 7), ('HELL MODE', 8)]
    glyphs = {}
    for text, row in rows:
        m = _title_fill_mask(src2, row)
        cols = [any(m[y][x] for y in range(24)) for x in range(160)]
        runs = []
        st = None
        for x, v in enumerate(cols):
            if v and st is None:
                st = x
            elif not v and st is not None:
                runs.append((st, x - 1))
                st = None
        if st is not None:
            runs.append((st, 159))
        letters = [c for c in text if c != ' ']
        if len(runs) != len(letters):
            raise ValueError(('title glyph segmentation failed', text, len(runs), len(letters)))
        for (x0, x1), ch in zip(runs, letters):
            glyphs[ch] = [[m[y][x] for x in range(x0, x1 + 1)] for y in range(24)]
    # R and V come from SURVIVAL MODE on TITLE_MEN3 row 2.
    m = _title_fill_mask(src3, 2)
    cols = [any(m[y][x] for y in range(24)) for x in range(160)]
    runs = []
    st = None
    for x, v in enumerate(cols):
        if v and st is None:
            st = x
        elif not v and st is not None:
            runs.append((st, x - 1))
            st = None
    if st is not None:
        runs.append((st, 159))
    for (x0, x1), ch in zip(runs, 'SURVIVALMODE'):
        if ch in 'RV':
            glyphs[ch] = [[m[y][x] for x in range(x0, x1 + 1)] for y in range(24)]
    # Synthesize B in the same style (not present in any English menu row).
    d_ys = [y for y in range(24) if any(glyphs['D'][y])]
    top = min(d_ys)
    pat = ['###########..', '##.......###.', '##........##.', '##........##.',
           '##.......###.', '##########...', '##.......###.', '##........##.',
           '##........##.', '##.........##', '##.........##', '##........##.',
           '##.......###.', '###########..']
    bm = [[False] * 13 for _ in range(24)]
    for i, line in enumerate(pat):
        for j, ch in enumerate(line):
            if ch == '#':
                bm[top + i][j] = True
    glyphs['B'] = bm
    return glyphs


def _render_title_masks(glyphs, text, maxw=146, gap=3, word_gap=12):
    words = text.split(' ')
    total = 0.0
    n_letters = 0
    for wi, word in enumerate(words):
        if wi:
            total += word_gap
        for ci, c in enumerate(word):
            if ci:
                total += gap
            total += len(glyphs[c][0])
            n_letters += 1
    scale = min(1.0, maxw / total)
    placed = []
    cur = 0.0
    for wi, word in enumerate(words):
        if wi:
            cur += word_gap * scale
        for ci, c in enumerate(word):
            if ci:
                cur += gap * scale
            bm = glyphs[c]
            w = len(bm[0])
            nw = max(1, int(round(w * scale)))
            sm = [[False] * nw for _ in range(24)]
            for nx in range(nw):
                if nw > 1:
                    sx = int(round(nx * (w - 1) / (nw - 1)))
                else:
                    sx = w // 2
                for y in range(24):
                    sm[y][nx] = bm[y][sx]
            placed.append((int(round(cur)), sm))
            cur += nw
    width = int(round(cur))
    startx = (160 - width) // 2
    fillmask = [[False] * 160 for _ in range(24)]
    for gx, bm in placed:
        w = len(bm[0])
        for y in range(24):
            row = fillmask[y]
            ny = bm[y]
            for xx in range(w):
                if ny[xx]:
                    row[startx + gx + xx] = True
    # One-pixel dark outline in the title-menu style.
    outmask = [row[:] for row in fillmask]
    tmp = [row[:] for row in outmask]
    for y in range(24):
        for x in range(160):
            if not outmask[y][x]:
                if (y > 0 and outmask[y - 1][x]) or (y < 23 and outmask[y + 1][x]) or \
                   (x > 0 and outmask[y][x - 1]) or (x < 159 and outmask[y][x + 1]):
                    tmp[y][x] = True
    return fillmask, tmp


def _find_exact_or_nearest(pal, rgb):
    colors = palette_colors(pal)
    for i, (r, g, b, a) in enumerate(colors):
        if (r, g, b) == rgb and a != 0:
            return i
    return nearest_color_index(pal, rgb)


def port_title_menus():
    src2 = decode_texture(os.path.join(PS2_DIR, 'TITLE_MEN2.BMP'))
    src3 = decode_texture(os.path.join(PS2_DIR, 'TITLE_MEN3.BMP'))
    glyphs = _title_extract_glyphs(src2, src3)
    fillmask, outmask = _render_title_masks(glyphs, TITLE_NEKO_EN)
    for name in ('TITLE_MEN3.BMP', 'TITLE_MEN4.BMP'):
        tex = decode_texture(os.path.join(PS2_DIR, name))
        pal = tex['pal']
        img = tex['img']
        W = tex['W']
        colors = palette_colors(pal)
        for xoff, bg_rgb in ((0, (19, 110, 114)), (168, (7, 228, 7))):
            bg_idx = _find_exact_or_nearest(pal, bg_rgb)
            # Detect the normal-row text fill colour from row 6 (CONFIG).
            fill_counts = {}
            for y in range(6 * 32, 6 * 32 + 24):
                for x in range(xoff, xoff + 160):
                    idx = img[y * W + x]
                    r, g, b, a = colors[idx]
                    mx = max(r, g, b)
                    mn = min(r, g, b)
                    if mx - mn < 14 and mx > 100:
                        fill_counts[idx] = fill_counts.get(idx, 0) + 1
            fill_idx = sorted(fill_counts.items(), key=lambda kv: -kv[1])[0][0]
            outline_idx = _find_exact_or_nearest(pal, (7, 8, 8))
            # The button face is a solid rectangle; clear the old Japanese row.
            for y in range(24):
                base = (224 + y) * W + xoff
                for x in range(160):
                    img[base + x] = bg_idx
            for y in range(24):
                base = (224 + y) * W + xoff
                for x in range(160):
                    if outmask[y][x]:
                        img[base + x] = outline_idx
            for y in range(24):
                base = (224 + y) * W + xoff
                for x in range(160):
                    if fillmask[y][x]:
                        img[base + x] = fill_idx
        write_patched_texture(name, encode_texture(tex, img))


def _font_text_mask(text, scale=3, gap=1):
    glyph_h = 7 * scale
    cur = 0
    placed = []
    for ch in text:
        if ch == ' ':
            cur += (3 + gap) * scale
            continue
        g = FONT[ch]
        for ry, row in enumerate(g):
            for rx, bit in enumerate(row):
                if bit == '1':
                    placed.append((cur + rx * scale, ry * scale))
        cur += (5 + gap) * scale
    width = cur - gap * scale
    mask = [[False] * width for _ in range(glyph_h)]
    for x, y in placed:
        for yy in range(y, y + scale):
            row = mask[yy]
            for xx in range(x, x + scale):
                row[xx] = True
    return mask


def _inpaint_and_replace(tex, bbox, english):
    pal = tex['pal']
    colors = palette_colors(pal)
    img = tex['img']
    W = tex['W']
    H = tex['H']
    x0, x1, y0, y1 = bbox
    px0 = max(0, x0 - 4)
    px1 = min(W - 1, x1 + 4)
    py0 = max(0, y0 - 4)
    py1 = min(H - 1, y1 + 4)
    lw = px1 - px0 + 1
    lh = py1 - py0 + 1
    mask = [[False] * lw for _ in range(lh)]
    for y in range(lh):
        base = (py0 + y) * W + px0
        row = mask[y]
        for x in range(lw):
            r, g, b, a = colors[img[base + x]]
            if min(r, g, b) > 185:
                row[x] = True
    # Dilate the old Japanese glyph mask to cover the outline and edge pixels.
    for _ in range(3):
        tmp = [row[:] for row in mask]
        for y in range(lh):
            for x in range(lw):
                if not mask[y][x]:
                    if (y > 0 and mask[y - 1][x]) or (y < lh - 1 and mask[y + 1][x]) or \
                       (x > 0 and mask[y][x - 1]) or (x < lw - 1 and mask[y][x + 1]):
                        tmp[y][x] = True
        mask = tmp
    cache = {}
    for y in range(lh):
        abs_y = py0 + y
        row = mask[y]
        x = 0
        while x < lw:
            if not row[x]:
                x += 1
                continue
            x_start = x
            while x < lw and row[x]:
                x += 1
            x_end = x - 1
            left = x_start - 1
            right = x_end + 1
            c0 = None
            c1 = None
            if left >= 0:
                idx = img[abs_y * W + px0 + left]
                c0 = colors[idx][:3]
            if right < lw:
                idx = img[abs_y * W + px0 + right]
                c1 = colors[idx][:3]
            if c0 is not None and c1 is not None:
                span = right - left
                for xx in range(x_start, x_end + 1):
                    t = (xx - left) / span
                    rgb = (int(round(c0[0] * (1 - t) + c1[0] * t)),
                           int(round(c0[1] * (1 - t) + c1[1] * t)),
                           int(round(c0[2] * (1 - t) + c1[2] * t)))
                    ci = cache.get(rgb)
                    if ci is None:
                        ci = nearest_color_index(pal, rgb)
                        cache[rgb] = ci
                    img[abs_y * W + px0 + xx] = ci
            elif c0 is not None or c1 is not None:
                c = c0 if c0 is not None else c1
                ci = cache.get(c)
                if ci is None:
                    ci = nearest_color_index(pal, c)
                    cache[c] = ci
                for xx in range(x_start, x_end + 1):
                    img[abs_y * W + px0 + xx] = ci

    # Draw the English message centred on the old text area.
    tm = _font_text_mask(english, scale=3, gap=1)
    th = len(tm)
    tw = len(tm[0])
    cx = (x0 + x1) // 2
    cy = (y0 + y1) // 2
    tx = cx - tw // 2
    ty = cy - th // 2
    fill_pts = set()
    for y in range(th):
        for x in range(tw):
            if tm[y][x]:
                fill_pts.add((ty + y, tx + x))
    out_pts = set(fill_pts)
    for y, x in fill_pts:
        out_pts.add((y - 1, x))
        out_pts.add((y + 1, x))
        out_pts.add((y, x - 1))
        out_pts.add((y, x + 1))
    white_idx = nearest_color_index(pal, (255, 255, 255))
    dark_idx = nearest_color_index(pal, (30, 15, 8))
    for y, x in out_pts:
        if 0 <= y < H and 0 <= x < W:
            img[y * W + x] = dark_idx
    for y, x in fill_pts:
        if 0 <= y < H and 0 <= x < W:
            img[y * W + x] = white_idx


def port_gift_textures():
    tsv_path = os.path.join(WORK, 'bfpc', 'gift_messages.tsv')
    rows = []
    for line in open(tsv_path, encoding='utf-8'):
        line = line.rstrip('\n')
        if not line or line.startswith('#'):
            continue
        parts = line.split('\t')
        if len(parts) < 7:
            continue
        rows.append((parts[0], int(parts[1]), int(parts[2]),
                     int(parts[3]), int(parts[4]), parts[6]))
    for name, x0, x1, y0, y1, english in rows:
        tex = decode_texture(os.path.join(PS2_DIR, name))
        if (tex['fields'][0], tex['fields'][1]) != (640, 480):
            raise ValueError(('unexpected gift texture size', name, tex['fields'][:2]))
        _inpaint_and_replace(tex, (x0, x1, y0, y1), english)
        write_patched_texture(name, encode_texture(tex, tex['img']))


def _pal_index_near(pal, rgb, require_opaque=False):
    best = None
    best_d = 1 << 30
    for i in range(256):
        r, g, b, a = pal[i * 4:i * 4 + 4]
        if require_opaque and a == 0:
            continue
        d = (r - rgb[0]) ** 2 + (g - rgb[1]) ** 2 + (b - rgb[2]) ** 2
        if d < best_d:
            best_d = d
            best = i
    return best


def _draw_pil_text(img, W, pal, text, cx, cy, max_w, max_h, size, fill_rgb, shadow_rgb=None, bold=True):
    from PIL import Image, ImageDraw, ImageFont
    font_path = '/usr/share/fonts/TTF/DejaVuSans-Bold.ttf'
    while size > 8:
        font = ImageFont.truetype(font_path, size)
        tmp = Image.new('L', (max_w + 40, max_h + 40), 0)
        d = ImageDraw.Draw(tmp)
        bb = d.textbbox((0, 0), text, font=font)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        if tw <= max_w and th <= max_h:
            break
        size -= 1
    if size <= 8:
        return
    mask = Image.new('L', (tw + 4, th + 4), 0)
    ImageDraw.Draw(mask).text((2 - bb[0], 2 - bb[1]), text, font=font, fill=255)
    m = mask.load()
    mw, mh = mask.size
    ox = int(round(cx - mw / 2))
    oy = int(round(cy - mh / 2))
    fill_idx = _pal_index_near(pal, fill_rgb, True)
    shadow_idx = None
    if shadow_rgb is not None:
        shadow_idx = _pal_index_near(pal, shadow_rgb, False)
    H = len(img) // W
    if shadow_idx is not None:
        for y in range(mh):
            for x in range(mw):
                if m[x, y] > 110:
                    yy, xx = oy + y + 2, ox + x + 2
                    if 0 <= yy < H and 0 <= xx < W:
                        img[yy * W + xx] = shadow_idx
    for y in range(mh):
        for x in range(mw):
            if m[x, y] > 96:
                yy, xx = oy + y, ox + x
                if 0 <= yy < H and 0 <= xx < W:
                    img[yy * W + xx] = fill_idx


def port_chapter_cards():
    info = open(os.path.join(WORK, 'bfps2', 'patched_data', 'CHAPTERFLOWINFO.DAT'), 'rb').read()
    for i in range(len(info) // 156):
        r = info[i * 156:(i + 1) * 156]
        code = r[4:36].split(b'\0', 1)[0].decode('ascii')
        label = r[36:68].split(b'\0', 1)[0].decode('ascii')
        title = r[68:100].split(b'\0', 1)[0].decode('ascii')
        for suffix, is_end in (('', False), ('_END', True)):
            name = code + suffix + '.BMP'
            src = os.path.join(PS2_DIR, name)
            if not os.path.exists(src):
                continue
            tex = decode_texture(src)
            pal = tex['pal']
            img = tex['img']
            W, H = tex['W'], tex['H']
            wvis, hvis = tex['fields'][0], tex['fields'][1]
            if is_end:
                # Fill the stamped card area with a flat mid gray and redraw text.
                gray = _pal_index_near(pal, (105, 105, 105), True)
                for y in range(hvis):
                    base = y * W
                    img[base:base + wvis] = bytes([gray]) * wvis
                _draw_pil_text(img, W, pal, title.upper() + ' END', wvis // 2, hvis // 2 + 2,
                               wvis - 24, hvis - 18, 30, (245, 245, 245), (25, 25, 25))
            else:
                for y in range(hvis):
                    base = y * W
                    img[base:base + wvis] = b'\0' * wvis
                if label == 'Ch0':
                    small = 'PROLOGUE'
                elif label.startswith('Ch'):
                    small = 'CHAPTER ' + label[2:]
                else:
                    small = label.upper()
                big = title.upper()
                _draw_pil_text(img, W, pal, small, wvis // 2, 15, wvis - 40, 20, 15,
                               (255, 255, 255), (0, 0, 0))
                _draw_pil_text(img, W, pal, big, wvis // 2, 61, wvis - 16, 48, 40,
                               (255, 255, 255), (0, 0, 0))
            out = encode_texture(tex, img)
            if len(out) > len(open(src, 'rb').read()):
                print('NOTE chapter grew:', name, len(out), 'orig', os.path.getsize(src))
            write_patched_texture(name, out)


if __name__ == '__main__':
    port_chapter_cards()
    port_config()
    port_soundmode()
    port_equipment()
    port_skill('SKILLUP.BMP')
    port_skill('SKILLUN.BMP')
    port_title_menus()
    port_gift_textures()
