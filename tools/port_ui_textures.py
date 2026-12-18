#!/usr/bin/env python3
"""Translate PS2 UI textures with PC English assets.

- CONFIG.BMP: replace the Japanese voice-list names with English names.
- SOUNDMODE.BMP: convert PC SoundMode.bmp to the PS2 mrgd00 texture format.

Reads from BF_WORK (default /tmp):
  bfps2/arc/ALLPAC-unpacked/CONFIG.BMP
  bfps2/arc/ALLPAC-unpacked/SOUNDMODE.BMP
  bfpc/bmp_adv/SoundMode.bmp
  bfpc/config_names.tsv
Writes:
  bfps2/patched_data/CONFIG.BMP
  bfps2/patched_data/SOUNDMODE.BMP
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


def compress_mzx_literal(data):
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
    sections = [orig_header] + [compress_mzx_literal(t) for t in tiles]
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
    sections = [section0] + [compress_mzx_literal(t) for t in tiles]
    out = build_mrgd(sections)
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, 'SOUNDMODE.BMP')
    open(path, 'wb').write(out)
    print('Wrote', path, len(out), 'bytes')


if __name__ == '__main__':
    port_config()
    port_soundmode()
