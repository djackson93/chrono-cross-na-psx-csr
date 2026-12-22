"""Lock or unlock rooms (see csr/locks.py for what locking means).

    python -m csr.lock --disc1 disc1.bin --rooms 446 479 --why "ISO run 2026-12-17"
    python -m csr.lock --disc1 disc1.bin --maps 26 37
    python -m csr.lock --disc1 disc1.bin --visits "D:/.../bridge/visits.txt" --upto-line 120
    python -m csr.lock --unlock 446
    python -m csr.lock --amend 602 059E 0626      only these patches change in locked room 602
    python -m csr.lock --list

--visits reads the map log the bridge writes while you play (bridge/visits.txt)
and locks every map in it, up to and including --upto-line (default: all).
Locking snapshots what the CURRENT rules make for each room, so build and
test first, then lock what passed.
"""
import argparse, re
from . import locks


def visited_maps(path, upto=None):
    maps = []
    for i, line in enumerate(open(path, encoding='utf-8', errors='replace'), 1):
        if upto and i > upto:
            break
        m = re.search(r'\bmap (\d+)', line)
        if m and int(m.group(1)) not in maps:
            maps.append(int(m.group(1)))
    return maps


def main():
    ap = argparse.ArgumentParser(description='Lock tested rooms so later rule changes leave them alone.')
    ap.add_argument('--disc1')
    ap.add_argument('--rooms', type=int, nargs='*', default=[], help='room file numbers')
    ap.add_argument('--maps', type=int, nargs='*', default=[], help='map numbers')
    ap.add_argument('--visits', help="the bridge's visits.txt")
    ap.add_argument('--upto-line', type=int, help='only the first N lines of --visits')
    ap.add_argument('--why', default='', help='a note kept with each locked room')
    ap.add_argument('--unlock', type=int, nargs='*', default=[], help='room file numbers to unlock')
    ap.add_argument('--amend', nargs='+', metavar=('FILE', 'OFFSET'),
                    help='room file then hex offsets: in this locked room, take ONLY these patches from the '
                         'current build; everything else stays as tested. Lock the room again after testing.')
    ap.add_argument('--list', action='store_true')
    a = ap.parse_args()

    if a.list:
        for fid, e in sorted(locks.locked_rooms().items()):
            print('map %4d  room file %4d  locked %s  %s' % (e.get('map', 0), fid, e.get('locked', '?'), e.get('why', '')))
        return
    if a.amend:
        lk = locks.load(); fid = a.amend[0]; e = lk['rooms'].get(str(fid))
        if not e:
            ap.error('room file %s is not locked (just edit it - no need to amend)' % fid)
        e['amend'] = sorted(set(e.get('amend', [])) | {o.upper().zfill(4) for o in a.amend[1:]})
        locks.save(lk)
        print('room file %s: amending %s - the rest stays as tested. Build, test, then lock it again.'
              % (fid, ', '.join(e['amend'])))
        return
    if a.unlock:
        lk = locks.load()
        for fid in a.unlock:
            print(('unlocked %d' % fid) if lk['rooms'].pop(str(fid), None) else ('%d was not locked' % fid))
        locks.save(lk)
        return

    maps = list(a.maps)
    if a.visits:
        maps += visited_maps(a.visits, a.upto_line)
    fids = list(a.rooms) + [368 + 3 * m for m in maps]
    if not fids:
        ap.error('nothing to lock: give --rooms, --maps or --visits')
    if not a.disc1:
        ap.error('--disc1 is needed to lock')
    from .disc import Disc
    from . import build, patches as P
    rooms = build.extract_rooms(Disc(a.disc1))
    build._LOCKS.clear()              # snapshot the current rules, not an older lock
    done = locks.lock(sorted(set(fids)), rooms, a.why, P.room_patches, build.msg_trims)
    print('locked %d room(s): maps %s' % (len(done), ', '.join(str((f - 368) // 3) for f in done)))
    skipped = sorted(set(fids) - set(done))
    if skipped:
        print('not locked (no such room, or nothing patched there): maps %s'
              % ', '.join(str((f - 368) // 3) for f in skipped))


if __name__ == '__main__':
    main()
