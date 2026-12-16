"""Print a room script in readable form.

    python -m csr.decompile --disc1 disc1.bin --file 455                 # entity table
    python -m csr.decompile --disc1 disc1.bin --file 455 --range 0471-0650
    python -m csr.decompile --disc1 disc1.bin --map 29 --range 0471-0650
    python -m csr.decompile --ram ram.bin --range 0471-0650              # from a RAM dump / savestate

Offsets are bytecode offsets: the numbers used in hand_patches.py, the CSV,
and the CSR Lua log. With --ram the script currently loaded in RAM is used
(bytecode start read from 0x800E14B8), so you see patched bytes as they are.
"""
import argparse
from .disc import Disc
from .sszl import decompress
from .script import RoomScript


def from_ram(path):
    ram = open(path, 'rb').read()
    base = int.from_bytes(ram[0xE14B8:0xE14BC], 'little') - 0x80000000
    for ne in range(1, 80):
        if int.from_bytes(ram[base - 4 - ne * 0x40:base - ne * 0x40], 'little') == ne:
            start = base - 4 - ne * 0x40
            return RoomScript(bytes(0x80) + ram[start:start + 0x10000])
    raise SystemExit('could not find the room script in this RAM dump')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--disc1'); ap.add_argument('--file', type=int); ap.add_argument('--map', type=int)
    ap.add_argument('--ram'); ap.add_argument('--range')
    a = ap.parse_args()
    if a.ram:
        rs = from_ram(a.ram)
    else:
        fid = a.file if a.file is not None else 368 + 3 * a.map
        d = Disc(a.disc1); full = d.read_file(fid)
        n = int.from_bytes(full[0:4], 'little')
        offs = [int.from_bytes(full[4 + 4 * i:8 + 4 * i], 'little') for i in range(n + 1)]
        rs = RoomScript(decompress(full[offs[3]:offs[4]]))
    if a.range:
        s, e = (int(x, 16) for x in a.range.split('-'))
        print(rs.listing(s, e))
    else:
        names = ['INIT', 'UPDATE', 'ON_ACTION', 'ON_COLLISION']
        for e, t in enumerate(rs.tabs):
            print('entity %2d: %s' % (e, ', '.join('%s %04X' % (names[i] if i < 4 else 's%d' % i, p) for i, p in enumerate(t) if p)))


if __name__ == '__main__':
    main()
