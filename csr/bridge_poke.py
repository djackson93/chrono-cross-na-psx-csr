"""Write a bridge command file that loads a savestate and makes the room's
script in RAM match either the current CSR table or the original game.

A savestate saved inside a room keeps that room's script bytes as they were
when it was saved (patched by whatever CSR table was loaded then). The CSR
Lua only patches a room when it loads, so after changing the table you would
have to leave and re-enter the room. This tool avoids that: it compares the
script bytes in the savestate with the bytes you want and writes `poke`
lines for every difference, then your own extra commands.

Usage (extra bridge commands are read from stdin, one per line):

    python -m csr.bridge_poke --disc1 disc1.bin --state "slot4.State" \
        --slot 4 --id 57 --out bridge/cmd.txt [--orig] [--skip 0x45B,0x484] \
        <<'EOF'
    tap Cross
    wait 60
    shot a1
    EOF

  --state   the .State file of that slot (copy it from BizHawk's State folder)
  --slot    BizHawk quick-save slot to load (0-9), or --loadfile NAME for a
            state saved with the bridge's `savefile` command
  --orig    poke the ORIGINAL script instead of the patched one
  --skip    leave these generated cutscene skips out (offsets, hex)

Watch out: if the room is still loading when the pokes land, the CSR Lua may
patch it again a few frames later ("LATE" lines in its log). Wait a few frames
after `load` (the tool adds `wait 3`) or check with a `peek` afterwards.
"""
import argparse
import struct
import sys
import zipfile

from .disc import Disc
from .sszl import decompress
from . import patches as P
from . import msgtext
from .script import RoomScript


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--disc1', required=True)
    a.add_argument('--state', required=True)
    g = a.add_mutually_exclusive_group(required=True)
    g.add_argument('--slot')
    g.add_argument('--loadfile')
    a.add_argument('--id', required=True)
    a.add_argument('--out', required=True)
    a.add_argument('--orig', action='store_true')
    a.add_argument('--skip', default='')
    o = a.parse_args()

    r = zipfile.ZipFile(o.state).read('Core.bin')[6:6 + 0x200000]
    base = struct.unpack('<I', r[0xE14B8:0xE14BC])[0]
    mapid = struct.unpack('<H', r[0xE57A6:0xE57A8])[0]
    fid = 368 + 3 * mapid

    d = Disc(o.disc1)
    full = d.read_file(fid)
    n = int.from_bytes(full[0:4], 'little')
    offs = [int.from_bytes(full[4 + 4 * i:8 + 4 * i], 'little') for i in range(n + 1)]
    data = decompress(full[offs[3]:offs[4]])
    if o.orig:
        target = RoomScript(data).code
    else:
        rp = P.room_patches(fid, data, msgtext.room_section(full, offs))
        if o.skip:
            drop = {int(x, 16) for x in o.skip.split(',')}
            rp['events'] = [e for e in rp['events'] if e['off'] not in drop]
        target = RoomScript(P.apply(data, rp)[0]).code

    b = base - 0x80000000
    L = ['id ' + o.id, ('load ' + o.slot) if o.slot else ('loadfile ' + o.loadfile), 'wait 3']
    i, N = 0, len(target)
    while i < N:
        if r[b + i] != target[i]:
            j = i
            while j < N and (r[b + j] != target[j] or (j + 1 < N and r[b + j + 1] != target[j + 1])):
                j += 1
            L.append('poke %08X %s' % (base + i, target[i:j].hex()))
            i = j
        else:
            i += 1
    L += [l.rstrip('\n') for l in sys.stdin if l.strip()]
    open(o.out, 'w').write('\n'.join(L) + '\n')
    print('map %d (file %d): %d lines -> %s' % (mapid, fid, len(L), o.out))


if __name__ == '__main__':
    main()
