# Baldr Force EXE (PS2) English Port

This project ports the English script and interface text from the PC English patch into the PlayStation 2 version of **Baldr Force EXE** (SLPM-65904).

It keeps the PS2 bytecode, voices, face icons, and timing tags. It does not include any game files or ISO images. You need your own legally owned copies of the PS2 game and the PC English patch.

## What the patch changes

- All 262 PS2 dialogue scripts: PC English text is inserted, PS2-only lines are translated, and branch targets and labels are fixed after text length changes.
- `TITLE.BIN` names and prompt text.
- `TOORU.WAZ`: English weapon and move names (210 name fields).
- `EQUIPMENTINFO.DAT` and the four alternate sets `EQUIPMENTINFO01.DAT` to `EQUIPMENTINFO04.DAT`: English descriptions for all 85 entries each.
- `ITEMINFO.DAT`: English item names and descriptions, including the three PS2-only items.
- `DATABASEINFO.DAT`: English character and glossary profiles.
- `SCENEINFO.DAT`: English scene and ending names.
- `BGMINFO.DAT`: English music titles.
- `CHAPTERFLOWINFO.DAT`: English chapter names.
- `FLOWINFO.DAT`: English scenario flow-chart text.

## Important script fixes

- Line wrap: PS2 lines are wrapped at 43 characters without a face icon and 38 characters with a face icon. A line equal to the full box width auto-wraps, so it would create an extra blank line and push text off the bottom.
- Long messages are split into extra pages by duplicating only the text display command. Page 2 and later keep their face and text style tags.
- The regex bug where `\d` matched the full-width `２` in `@a1２` is fixed. All digit patterns use `[0-9]`.
- A scan of all 262 patched scripts (28,068 text records) found no remaining non-ASCII characters and no lines over the width limit.

## Requirements

- Linux (tested on Linux with Python 3).
- Python 3.
- PCSX2 for testing.
- Your own PS2 ISO of Baldr Force EXE (SLPM-65904).
- Your own PC English patch files:
  - `BaldrForceSE/Script.pac`
  - `BaldrForceSE/Table.pac`
  - `BaldrForceSE/Dat/Waza/TOORU.WAZ`
- About 9 GB of free space in `/tmp` while building (the ISO copy is about 4.3 GB).

The scripts use these working folders:

```text
/tmp/bfps2/iso                  Extracted PS2 ISO files
/tmp/bfps2/arc/ALLPAC-unpacked  Extracted ALLPAC files
/tmp/bfps2/text_out             Extracted PS2 text tables
/tmp/bfps2/patched_scripts      Rebuilt PS2 scripts
/tmp/bfps2/patched_data         Rebuilt interface data files
/tmp/bfps2/patched              Repacked ALLPAC.HED and ALLPAC.MRG
/tmp/bfpc/bins                  Extracted PC Script.pac files
/tmp/bfpc/table                 Extracted PC Table.pac files
/tmp/bfpc/text                  Extracted PC English text
```

## Reproduce the patch

Set these variables first:

```bash
export BALDR_PC=/tmp/pcpatch/BaldrForceSE
export BALDR_PC_WAZ="$BALDR_PC/Dat/Waza"
export ISO_SRC=/path/to/BaldrForceEXE.iso
```

Copy your PC English patch folder to `/tmp/pcpatch` (or change `BALDR_PC` above so it points to your copy).

### 1. Extract the PS2 ISO and ALLPAC

Use any ISO extraction tool, for example `7z`:

```bash
mkdir -p /tmp/bfps2/iso /tmp/bfps2/arc/ALLPAC-unpacked /tmp/bfpc
7z x -y -o/tmp/bfps2/iso "$ISO_SRC"
python3 tools/extract_allpac.py /tmp/bfps2/iso /tmp/bfps2/arc/ALLPAC-unpacked
python3 tools/extract_text.py
```

`extract_text.py` writes the PS2 text index to `/tmp/bfps2/text_out/scripts.tsv`.

### 2. Unpack the PC files and extract PC English text

```bash
python3 tools/unpack_pac.py "$BALDR_PC/Script.pac" /tmp/bfpc/bins
python3 tools/extract_pc_text.py
python3 tools/unpack_pac.py "$BALDR_PC/Table.pac" /tmp/bfpc/table
cp translations/pc_leftover_translations.tsv /tmp/bfpc/
cp translations/ps2_only_translations.tsv /tmp/bfpc/
cp translations/equipment_variant_translations.tsv /tmp/bfpc/
```

### 3. Patch the PS2 scripts

```bash
python3 tools/port_pc_text.py
```

This creates the rebuilt scripts in `/tmp/bfps2/patched_scripts`.

### 4. Patch the interface data files

```bash
python3 tools/port_interface.py
```

This creates the rebuilt interface files in `/tmp/bfps2/patched_data`. It reads `TOORU.WAZ` from `BALDR_PC_WAZ`.

### 5. Repack ALLPAC

```bash
python3 tools/repack_patch.py
```

This creates `/tmp/bfps2/patched/ALLPAC.HED` and `/tmp/bfps2/patched/ALLPAC.MRG`.

### 6. Write the patch into a copy of the ISO

```bash
python3 tools/patch_iso.py "$ISO_SRC" /tmp/bfps2/patched.iso
```

`patch_iso.py` uses the ALLPAC sector offsets for the NTSC-J SLPM-65904 disc:

- ALLPAC.HED: sector `1709123` (byte offset `1709123 * 2048`)
- ALLPAC.MRG: sector `1709165` (byte offset `1709165 * 2048`)

Keep the original ISO safe. The script writes to the output path and verifies the bytes after writing.

### 7. Check the result

```bash
python3 tools/check_scripts.py
```

Expected result:

```text
Checked text records: 28068
Non-ASCII text records: 0
Lines over width limit: 0
```

### 8. Test in PCSX2

```bash
pcsx2 -fastboot /tmp/bfps2/patched.iso
```

Press **F9** for the software renderer if the title menu is black. In PCSX2 this also works by setting `Settings > Graphics > Renderer` to `Software`.

## Translation files

- `translations/ps2_only_translations.tsv`: English lines for PS2-only dialogue.
- `translations/pc_leftover_translations.tsv`: Cleaned English lines for PC records that still had Japanese text.
- `translations/equipment_variant_translations.tsv`: English descriptions for the 40 unique alternate equipment descriptions used by `EQUIPMENTINFO01` to `EQUIPMENTINFO04`.

## Notes

- The PC base `EquipmentInfo.DAT` descriptions are reused where an alternate PS2 set has the same Japanese text. Only the 40 changed descriptions are translated in the variant TSV.
- `ITEMINFO.DAT` item 3 and 4 descriptions use the PS2 gift effect text (dress-up parts for Kiyoka and Shindou), while their names follow the PC patch.
- `CONTACT BOMB γ` keeps the PC patch name. The `γ` character is stored as Shift-JIS in the interface data, not in the dialogue script.
- This repository does not contain translated game data, only the tools and translation tables.
