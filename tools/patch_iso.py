#!/usr/bin/env python3
"""Write the repacked ALLPAC files and patched SLPM_659.04 into a PS2 ISO copy.

Usage: python3 patch_iso.py <original.iso> <output.iso>
The offsets below match the NTSC-J SLPM-65904 disc used by this project.
The SLPM step is skipped when bfps2/patched/SLPM_659.04 does not exist.
"""
import os, shutil, sys

HED_OFFSET = 1709123 * 2048
MRG_OFFSET = 1709165 * 2048
SLPM_SECTOR = 681  # SLPM_659.04;1 from the ISO9660 root directory
SLPM_OFFSET = SLPM_SECTOR * 2048
SLPM_SIZE = 2923776
WORK = os.environ.get('BF_WORK', '/tmp')
HED_PATH = os.path.join(WORK, 'bfps2', 'patched', 'ALLPAC.HED')
MRG_PATH = os.path.join(WORK, 'bfps2', 'patched', 'ALLPAC.MRG')
SLPM_PATH = os.path.join(WORK, 'bfps2', 'patched', 'SLPM_659.04')


def main(src, dst):
    if not os.path.exists(src):
        raise SystemExit('Input ISO not found: ' + src)
    hed = open(HED_PATH, 'rb').read()
    mrg = open(MRG_PATH, 'rb').read()
    slpm = None
    if os.path.exists(SLPM_PATH):
        slpm = open(SLPM_PATH, 'rb').read()
        if len(slpm) != SLPM_SIZE:
            raise SystemExit(f'Bad SLPM size: {len(slpm)} != {SLPM_SIZE}')
    if os.path.abspath(src) != os.path.abspath(dst):
        shutil.copyfile(src, dst)
    with open(dst, 'r+b') as f:
        f.seek(HED_OFFSET)
        f.write(hed)
        f.seek(MRG_OFFSET)
        f.write(mrg)
        f.seek(HED_OFFSET)
        assert f.read(len(hed)) == hed, 'HED verify failed'
        f.seek(MRG_OFFSET)
        assert f.read(len(mrg)) == mrg, 'MRG verify failed'
        if slpm is not None:
            f.seek(SLPM_OFFSET)
            f.write(slpm)
            f.seek(SLPM_OFFSET)
            assert f.read(len(slpm)) == slpm, 'SLPM verify failed'
    print('Patched', dst, 'at HED', HED_OFFSET, 'MRG', MRG_OFFSET,
          'SLPM', SLPM_OFFSET, 'strings', slpm is not None)


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('Usage: python3 patch_iso.py <original.iso> <output.iso>')
    main(sys.argv[1], sys.argv[2])
