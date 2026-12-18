#!/usr/bin/env python3
"""Port translated PC interface data into PS2 data files (English text only)."""
import os, re

WORK = os.environ.get('BF_WORK', '/tmp')
PC_TABLE = os.path.join(WORK, 'bfpc', 'table')
PS_DIR = os.path.join(WORK, 'bfps2', 'arc', 'ALLPAC-unpacked')
EQUIP_VARIANTS_TSV = os.path.join(WORK, 'bfpc', 'equipment_variant_translations.tsv')
PC_WAZ = os.environ.get('BALDR_PC_WAZ', os.path.join(WORK, 'pcpatch', 'BaldrForceSE', 'Dat', 'Waza'))
OUT = os.path.join(WORK, 'bfps2', 'patched_data')
os.makedirs(OUT, exist_ok=True)


def read(p):
    return open(p, 'rb').read()


def write(name, data):
    open(os.path.join(OUT, name), 'wb').write(data)


def cstr(buf):
    return buf.split(b'\0', 1)[0]


# 1. EQUIPMENTINFO.DAT: 85 fixed 240-byte descriptions. PC is English.
pc = read(f'{PC_TABLE}/EquipmentInfo.DAT')
ps = read(f'{PS_DIR}/EQUIPMENTINFO.DAT')
assert len(pc) == len(ps) == 85 * 240
base_jp = [cstr(ps[i * 240:(i + 1) * 240]).decode('cp932') for i in range(85)]
base_en = [cstr(pc[i * 240:(i + 1) * 240]) for i in range(85)]
out = bytearray()
for i in range(85):
    s = base_en[i]
    assert len(s) <= 239 and all(b < 0x80 for b in s), i
    r = s + b'\0' + b'\0' * (240 - len(s) - 1)
    out += r
write('EQUIPMENTINFO.DAT', bytes(out))

# Variant equipment sets (PS2-only weapon skins). Use the PC base description
# when the Japanese text matches, otherwise use the variant translation TSV.
import csv
var_en = {r['jp']: r['en'] for r in csv.DictReader(open(EQUIP_VARIANTS_TSV, encoding='utf-8'), delimiter='\t')}
for suffix in ('01', '02', '03', '04'):
    name = f'EQUIPMENTINFO{suffix}.DAT'
    ps = read(f'{PS_DIR}/{name}')
    assert len(ps) == 85 * 240
    out = bytearray()
    for i in range(85):
        jp = cstr(ps[i * 240:(i + 1) * 240]).decode('cp932')
        if jp == base_jp[i]:
            s = base_en[i]
        else:
            assert jp in var_en, (name, i, jp)
            s = var_en[jp].encode('ascii')
        assert len(s) <= 239 and all(b < 0x80 for b in s), (name, i, len(s))
        out += s + b'\0' + b'\0' * (240 - len(s) - 1)
    write(name, bytes(out))

# 2. ITEMINFO.DAT: 292-byte records (4-byte flags, 32-byte name, 256-byte desc).
# PC has 47 items in a different order; PS2 has 3 extra items (8, 9, 10).
pc = read(f'{PC_TABLE}/ItemInfo.DAT')
ps = read(f'{PS_DIR}/ITEMINFO.DAT')
assert len(pc) == 47 * 292 and len(ps) == 50 * 292
item_map = {}  # ps2 index -> pc index
for k in range(6): item_map[0 + k] = 21 + k      # gifts
item_map[6] = 15; item_map[7] = 16               # stopwatch, hyper drive
item_map[11] = 19; item_map[12] = 20             # school play, Renn photo
for k in range(6): item_map[13 + k] = 0 + k      # mini characters
for k in range(9): item_map[19 + k] = 6 + k      # necklaces, signs, albums
item_map[28] = 17; item_map[29] = 18             # good/bad partner
for k in range(20): item_map[30 + k] = 27 + k    # weapons
assert sorted(item_map.values()) == list(range(47))
extra = {
    8: ('Neko Essence', '    Allows you to play Baldr Neko Force'),
    9: ('Naha', '    Lets you use Liang and Naha'),
    10: ('Bunyo', '    Lets you use Bachelor and Bunyo'),
}
# PS2 changed Liang's and Bachelor's gifts to dress-up parts; keep PS2 effect text.
item_desc_override = {
    3: '    Dress-up part: Kiyoka type',
    4: '    Dress-up part: Shindou type',
}


def fixed_str(s, width):
    b = s.encode('cp932')
    assert len(b) < width, (s, len(b), width)
    return b + b'\0' + b'\0' * (width - len(b) - 1)


out = bytearray()
for j in range(50):
    flags = ps[j * 292:j * 292 + 4]
    if j in item_map:
        i = item_map[j]
        name = cstr(pc[i * 292 + 4:i * 292 + 36]).decode('cp932')
        desc = cstr(pc[i * 292 + 36:(i + 1) * 292]).decode('cp932').rstrip()
        desc = item_desc_override.get(j, desc)
    else:
        name, desc = extra[j]
    out += flags + fixed_str(name, 32) + fixed_str(desc, 256)
write('ITEMINFO.DAT', bytes(out))

# 3. DATABASEINFO.DAT: 17 records x 4116 bytes (4 id + 16 name + 4096 desc).
pc = read(f'{PC_TABLE}/DatabaseInfo.DAT')
ps = read(f'{PS_DIR}/DATABASEINFO.DAT')
assert len(pc) == len(ps) == 17 * 4116
out = bytearray()
for i in range(17):
    p = pc[i * 4116:(i + 1) * 4116]
    s = ps[i * 4116:(i + 1) * 4116]
    name = cstr(p[4:20])
    desc = cstr(p[20:])
    if i == 16:
        desc = ('Name@n  NOG@n@nSex@n  Male@n@nDate of Birth@n  Unknown@n@nBlood Type@n  Unknown@n@n'
                'Assignment@n  A certain game company@n  Programmer@n@nEducation@n  Unknown@n@n'
                'Standard Ability Code@n  Stamina: 10@n  Intelligence: 15@n  Agility: 12@n'
                'Skill Code@n  Shomyclum Handling: Rank 5@n  F***ing: Rank 5@n  Programming: Rank 5@n'
                'Personality Profile@n  NOG-tan (;´Д`) haa haa').encode('cp932')
    out += s[:4] + name + b'\0' + b'\0' * (15 - len(name)) + desc + b'\0' + b'\0' * (4095 - len(desc))
write('DATABASEINFO.DAT', bytes(out))

# 4. SCENEINFO.DAT: 272-byte records; PC records map by 4-byte scene id.
pc = read(f'{PC_TABLE}/SceneInfo.DAT')
ps = read(f'{PS_DIR}/SCENEINFO.DAT')
assert len(pc) == 16 * 272 and len(ps) == 41 * 272
out = bytearray(ps)
by_id = {}
for j in range(41):
    by_id.setdefault(int.from_bytes(ps[j * 272:j * 272 + 4], 'little'), j)
for i in range(16):
    pid = int.from_bytes(pc[i * 272:i * 272 + 4], 'little')
    j = by_id[pid]
    name = cstr(pc[i * 272 + 16:(i + 1) * 272])
    r = out[j * 272:(j + 1) * 272]
    out[j * 272:j * 272 + 16] = r[:16]
    out[j * 272 + 16:(j + 1) * 272] = name + b'\0' + b'\0' * (255 - len(name))
ps2_only = {
    0: 'New Opening',
    1: 'BALDR FORCE EXE Opening',
    2: 'Intermission Movie',
    3: 'BALDR FORCE Opening',
    20: 'Baldr Neko Force Opening',
}
for j, name in ps2_only.items():
    b = name.encode('ascii')
    out[j * 272 + 16:(j + 1) * 272] = b + b'\0' + b'\0' * (255 - len(b))
write('SCENEINFO.DAT', bytes(out))

# 5. BGMINFO.DAT: 30 records x 68 bytes (64 title + 4 PS2 data bytes kept).
pc = read(f'{PC_TABLE}/BGMInfo.DAT')
ps = read(f'{PS_DIR}/BGMINFO.DAT')
assert len(pc) == len(ps) == 30 * 68
out = bytearray()
for i in range(30):
    title = cstr(pc[i * 68:i * 68 + 64]).decode('cp932')
    if i == 0 and title.startswith('01：'):
        title = '01：Opening.wav'
    b = title.encode('cp932')
    assert len(b) < 64
    out += b + b'\0' + b'\0' * (63 - len(b)) + ps[i * 68 + 64:(i + 1) * 68]
write('BGMINFO.DAT', bytes(out))

# 6. CHAPTERFLOWINFO.DAT: 62 records x 156 bytes.
# +4 code, +36 label, +68 title, +100 subtitle, +132 metadata.
pc = read(f'{PC_TABLE}/ChapterFlowInfo.DAT')
ps = read(f'{PS_DIR}/CHAPTERFLOWINFO.DAT')
assert len(pc) == len(ps) == 62 * 156
out = bytearray()
for i in range(62):
    p = pc[i * 156:(i + 1) * 156]
    s = ps[i * 156:(i + 1) * 156]
    label = cstr(p[36:68])
    title = cstr(p[68:100])
    assert len(label) < 32 and len(title) < 32
    r = (s[:36] + label + b'\0' + b'\0' * (31 - len(label)) +
         title + b'\0' + b'\0' * (31 - len(title)) +
         b'\0' * 32 + s[132:156])
    assert len(r) == 156
    out += r
write('CHAPTERFLOWINFO.DAT', bytes(out))

# 7. FLOWINFO.DAT: 326 records x 168 bytes; text at +8..+143; keep PS2 meta.
pc = read(f'{PC_TABLE}/FlowInfo.DAT')
ps = read(f'{PS_DIR}/FLOWINFO.DAT')
assert len(pc) == len(ps) == 326 * 168
out = bytearray()
for i in range(326):
    p = pc[i * 168:(i + 1) * 168]
    s = ps[i * 168:(i + 1) * 168]
    text = cstr(p[8:144])
    assert len(text) < 136 and all(b < 0x80 for b in text), i
    r = s[:8] + text + b'\0' + b'\0' * (135 - len(text)) + s[144:168]
    assert len(r) == 168
    out += r
write('FLOWINFO.DAT', bytes(out))

# 8. TOORU.WAZ: copy only English weapon/move names from PC WAZ over PS2 names.
pc = read(f'{PC_WAZ}/TOORU.WAZ')
ps = read(f'{PS_DIR}/TOORU.WAZ')
assert len(pc) == len(ps)
out = bytearray(ps)
pat = b'\x40\x00\x40\x00\x00\x00'
name_offsets = []
# first record's name is at offset 2
name_offsets.append(2)
for m in re.finditer(re.escape(pat), pc):
    st = m.start() + 6
    end = pc.find(b'\0', st, st + 48)
    if end < 0:
        continue
    raw = pc[st:end]
    if len(raw) < 2 or len(raw) > 40:
        continue
    if not (65 <= raw[0] <= 90):
        continue
    if sum(1 for b in raw if 32 <= b < 127) / len(raw) < 0.7:
        continue
    ps_end = ps.find(b'\0', st, st + 48)
    if ps_end < 0:
        continue
    praw = ps[st:ps_end]
    if praw == raw or not any(b >= 0x80 for b in praw):
        continue
    name_offsets.append(st)

for st in name_offsets:
    pc_end = pc.find(b'\0', st, st + 48)
    ps_end = ps.find(b'\0', st, st + 48)
    assert pc_end >= 0 and ps_end >= 0, st
    new = pc[st:pc_end]
    out[st:st + len(new) + 1] = new + b'\0'
    # clean old trailing bytes between new end and old end
    fill_start = st + len(new) + 1
    if fill_start <= ps_end:
        out[fill_start:ps_end + 1] = b'\xcc' * (ps_end + 1 - fill_start)
write('TOORU.WAZ', bytes(out))

print('Wrote interface files to', OUT)
print('TOORU name replacements:', len(name_offsets))
for f in sorted(os.listdir(OUT)):
    print(f, len(read(os.path.join(OUT, f))))
