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
- `SLPM_659.04`: 660 English UI strings patched in place (config labels and help, save/load and memory-card messages, menu help, status labels, character names, and concise English profiles for all 75 database enemies). Each enemy profile line is at most 35 characters, and long profiles use two rows of the same profile group. The DB box shows each row as one line, so a longer row would break in the middle of a word.
- All 62 chapter title cards (`CHAPTER_*.BMP`) and their 62 `_END` cards: Japanese titles removed and redrawn in English.
- `CONFIG.BMP`: English character names in the voice list, using the names from the PC English patch.
- `SOUNDMODE.BMP`: English song titles, converted from the PC English `SoundMode.bmp`.
- `EQUIPMENT.BMP`: English status labels (`ARMED`, `LOCK`, `IN DEV`, `DECODED`) copied from PC `Equipment.bmp`.
- `SKILLUP.BMP` and `SKILLUN.BMP`: English suspend label and message copied from PC `SkillUp.bmp`.
- `TITLE_MEN3.BMP` and `TITLE_MEN4.BMP`: English `BALDR NEKO FORCE` mode label in the last menu row.
- `OAYANE.BMP`, `OMINORI.BMP`, `OREN.BMP`, `ORYAN.BMP`, `OBATCHELOR.BMP`, `OTSUKINA.BMP`: English present-reward messages. The PC patch has no matching images, so the Japanese text is removed and English text is drawn with the tool font; item names come from PC `ItemInfo.DAT`.

The Japanese staff-roll image `STAFF.BMP` is left unchanged because the PC English patch `staffroll1.bmp` is also Japanese.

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
  - `BaldrForceSE/BMP_adv.pac`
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
/tmp/bfpc/bmp_adv                Extracted PC BMP_adv.pac files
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
python3 tools/unpack_pac.py "$BALDR_PC/BMP_adv.pac" /tmp/bfpc/bmp_adv
cp translations/pc_leftover_translations.tsv /tmp/bfpc/
cp translations/ps2_only_translations.tsv /tmp/bfpc/
cp translations/equipment_variant_translations.tsv /tmp/bfpc/
cp translations/config_names.tsv /tmp/bfpc/
cp translations/gift_messages.tsv /tmp/bfpc/
```

### 3. Patch the PS2 scripts

```bash
python3 tools/port_pc_text.py
```

This creates the rebuilt scripts in `/tmp/bfps2/patched_scripts`.

### 4. Patch the interface data files and UI textures

```bash
python3 tools/port_interface.py
python3 tools/port_ui_textures.py
python3 tools/port_executable.py
```

This creates the rebuilt interface files in `/tmp/bfps2/patched_data` (including the rebuilt chapter cards) and the patched executable in `/tmp/bfps2/patched/SLPM_659.04`. It reads `TOORU.WAZ` from `BALDR_PC_WAZ`, `SoundMode.bmp`, `Equipment.bmp`, and `SkillUp.bmp` from `/tmp/bfpc/bmp_adv`, and `config_names.tsv` and `gift_messages.tsv` from `/tmp/bfpc`. The texture tool handles the PS2 4-bit and 8-bit `mrgd00` formats in the UI files.

`port_executable.py` also checks the enemy profile rows in `translations/executable_strings.tsv`. It prints a `WARNING:` line when a profile line is longer than 35 characters, has a third English line, or when line 2 is not in the next row of its profile group. Warnings do not stop the build, so read the build output.

### 5. Repack ALLPAC

```bash
python3 tools/repack_patch.py
```

This creates `/tmp/bfps2/patched/ALLPAC.HED` and `/tmp/bfps2/patched/ALLPAC.MRG`. If a rebuilt file is larger than its old ALLPAC slot, the script stores it in unused space at the end of ALLPAC.MRG and updates its HED entry. It refuses to relocate when no real free space exists; rebuilt UI textures are MZX-compressed to fit their original slots, so no unnamed ALLPAC files are overwritten. ALLPAC.MRG keeps its original size.

### 6. Write the patch into a copy of the ISO

```bash
python3 tools/patch_iso.py "$ISO_SRC" /tmp/bfps2/patched.iso
```

`patch_iso.py` uses the ALLPAC sector offsets for the NTSC-J SLPM-65904 disc:

- ALLPAC.HED: sector `1709123` (byte offset `1709123 * 2048`)
- ALLPAC.MRG: sector `1709165` (byte offset `1709165 * 2048`)
- SLPM_659.04: sector `681` (byte offset `681 * 2048`), written when `/tmp/bfps2/patched/SLPM_659.04` exists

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

## Use the xdelta patch

`BaldrForceEXE-PS2-English.xdelta` is a small patch file (about 1.6 MB) that makes the English ISO from the original Japanese ISO. It does not contain any game data, only the difference between the two ISOs.

Download it from the repository: [BaldrForceEXE-PS2-English.xdelta](https://github.com/douggle/baldr-force-exe-ps2-english/raw/main/BaldrForceEXE-PS2-English.xdelta)

SHA-256 checksums:

```text
BaldrForceEXE-PS2-English.xdelta  178e3fa564cfcc0dc863e8c1787e1a79b56f8108c0d2b77a43b3805f4a1b8584
English ISO (after patching)      af1271724201af5c53255087ce9670e875f8ab61fd4a4e1131036f5842317bf2
```

Use it on an unmodified copy of the original Japanese PS2 ISO:

- File name: `Baldr Force EXE (Japan).iso`
- Game: Baldr Force EXE (NTSC-J, SLPM-65904)
- Size: 4,308,369,408 bytes

If your ISO has a different size or is already patched, the patch will fail.

To apply it with DeltaPatcher:

1. Download DeltaPatcher from [github.com/marco-calautti/DeltaPatcher](https://github.com/marco-calautti/DeltaPatcher) and start it.
2. Open the **Apply patch** tab.
3. Set **Original file** to your original Japanese ISO.
4. Set **XDelta patch** to `BaldrForceEXE-PS2-English.xdelta`.
5. Check **Keep original file** so you keep your Japanese ISO.
6. Click **Apply patch**.

DeltaPatcher writes the English ISO next to the original file. If you do not check **Keep original file**, DeltaPatcher removes the original file and renames the English ISO over it.

The patched ISO has the same size as the original (4,308,369,408 bytes).

## Translation files

- `translations/ps2_only_translations.tsv`: English lines for PS2-only dialogue.
- `translations/pc_leftover_translations.tsv`: Cleaned English lines for PC records that still had Japanese text.
- `translations/equipment_variant_translations.tsv`: English descriptions for the 40 unique alternate equipment descriptions used by `EQUIPMENTINFO01` to `EQUIPMENTINFO04`.
- `translations/config_names.tsv`: English character names for the PS2 `CONFIG.BMP` voice list, mapped to their positions and Japanese names.
- `translations/gift_messages.tsv`: English present-reward messages for the six PS2 `O*.BMP` images, with text positions and Japanese source text.
- `translations/executable_strings.tsv`: English replacements for UI strings in `SLPM_659.04`, with file offsets, original byte lengths, and Japanese source text.

## Windows build steps (PowerShell)

The same Python tools work on Windows. The scripts read the work-folder path from the `BF_WORK` environment variable. On Linux `BF_WORK` defaults to `/tmp`; on Windows set it to a folder such as `C:\bfpatch`.

### Windows requirements

- Python 3 from [python.org](https://www.python.org/downloads/). During install, check **Add python.exe to PATH**.
- 7-Zip from [7-zip.org](https://www.7-zip.org/).
- PCSX2 for testing.
- About 9 GB free on the drive that holds `C:\bfpatch`.
- Your own PS2 ISO and your own PC English patch folder.

Use a path without spaces when possible. Keep `C:\bfpatch` on the same drive as your ISO if you can.

### 1. Open PowerShell and set the paths

```powershell
$env:BF_WORK = 'C:\bfpatch'
$env:BALDR_PC = 'C:\bfpatch\pcpatch\BaldrForceSE'
$env:BALDR_PC_WAZ = "$env:BALDR_PC\Dat\Waza"
$env:ISO_SRC = 'C:\path\to\BaldrForceEXE.iso'
```

Copy your PC English patch folder to `C:\bfpatch\pcpatch` so it contains `BaldrForceSE\Script.pac`, `BaldrForceSE\Table.pac`, `BaldrForceSE\BMP_adv.pac`, and `BaldrForceSE\Dat\Waza\TOORU.WAZ`.

Keep these environment variables in the same PowerShell window for all steps.

### 2. Make the work folders and extract the ISO

```powershell
New-Item -ItemType Directory -Force -Path `
  "$env:BF_WORK\bfps2\iso", `
  "$env:BF_WORK\bfps2\arc\ALLPAC-unpacked", `
  "$env:BF_WORK\bfpc" | Out-Null
& 'C:\Program Files\7-Zip\7z.exe' x -y "-o$env:BF_WORK\bfps2\iso" $env:ISO_SRC
python tools\extract_allpac.py "$env:BF_WORK\bfps2\iso" "$env:BF_WORK\bfps2\arc\ALLPAC-unpacked"
python tools\extract_text.py
```

If 7-Zip is installed in a different place, change the `7z.exe` path in the command.

### 3. Unpack the PC files and extract PC English text

```powershell
python tools\unpack_pac.py "$env:BALDR_PC\Script.pac" "$env:BF_WORK\bfpc\bins"
python tools\extract_pc_text.py
python tools\unpack_pac.py "$env:BALDR_PC\Table.pac" "$env:BF_WORK\bfpc\table"
python tools\unpack_pac.py "$env:BALDR_PC\BMP_adv.pac" "$env:BF_WORK\bfpc\bmp_adv"
Copy-Item translations\*.tsv "$env:BF_WORK\bfpc\"
```

### 4. Patch the scripts, interface data, and UI textures

```powershell
python tools\port_pc_text.py
python tools\port_interface.py
python tools\port_ui_textures.py
python tools\port_executable.py
python tools\repack_patch.py
```

`port_interface.py` reads `TOORU.WAZ` from `BALDR_PC_WAZ`. `port_ui_textures.py` reads `SoundMode.bmp` from `$env:BF_WORK\bfpc\bmp_adv` and `config_names.tsv` from `$env:BF_WORK\bfpc`. `port_executable.py` writes `$env:BF_WORK\bfps2\patched\SLPM_659.04` and prints `WARNING:` lines for bad enemy profile line breaks.

### 5. Write the patch into a copy of the ISO

```powershell
python tools\patch_iso.py $env:ISO_SRC "$env:BF_WORK\bfps2\patched.iso"
```

The original ISO is not changed. Keep it safe.

### 6. Check the result

```powershell
python tools\check_scripts.py
```

Expected result:

```text
Checked text records: 28068
Non-ASCII text records: 0
Lines over width limit: 0
```

### 7. Test in PCSX2

Open PCSX2 and boot `C:\bfpatch\bfps2\patched.iso`. Press **F9** for the software renderer if the title menu is black, or set `Settings > Graphics > Renderer` to `Software`.

## Notes

- The PC base `EquipmentInfo.DAT` descriptions are reused where an alternate PS2 set has the same Japanese text. Only the 40 changed descriptions are translated in the variant TSV.
- `ITEMINFO.DAT` item 3 and 4 descriptions use the PS2 gift effect text (dress-up parts for Kiyoka and Shindou), while their names follow the PC patch.
- `CONTACT BOMB γ` keeps the PC patch name. The `γ` character is stored as Shift-JIS in the interface data, not in the dialogue script.
- This repository does not contain translated game data, only the tools and translation tables.
