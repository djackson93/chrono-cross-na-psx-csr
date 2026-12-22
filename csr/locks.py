"""Locked rooms: rooms that have passed a play-test keep their exact patches.

Why: the generator's rules keep improving (a new rule fixes one scene) and
every rule change can quietly change rooms that were already tested and
signed off. A locked room is built from the bytes stored in csr/locked.json,
whatever the current rules would make. New rules only reach unlocked rooms.

The build still works out what the current rules WOULD make for each locked
room and reports any difference (build/LOCKED-DRIFT.txt) without applying it.
To take a rule change into a locked room on purpose: unlock it, rebuild,
re-test it, lock it again.

    python -m csr.lock --disc1 disc1.bin --rooms 446 479        lock rooms (by room file)
    python -m csr.lock --disc1 disc1.bin --maps 26 37           lock rooms (by map number)
    python -m csr.lock --disc1 disc1.bin --visits bridge/visits.txt --upto-line 120
                                                                lock every map in a play-test log
    python -m csr.lock --unlock 446                             unlock
    python -m csr.lock --amend 602 059E 0626 0B2A 0903          change only these patches
                                                                in a locked room (see amend())
    python -m csr.lock --list
"""
import hashlib, json, os, time

HERE = os.path.dirname(__file__)
LOCKED = os.path.join(HERE, 'locked.json')


def load():
    if os.path.exists(LOCKED):
        return json.load(open(LOCKED, encoding='utf-8'))
    return {'_about': 'Rooms that passed a play-test. The build uses these exact patches for them. '
                      'How it works and how to unlock: see csr/locks.py.', 'rooms': {}}


def save(lk):
    with open(LOCKED, 'w', encoding='utf-8') as f:
        json.dump(lk, f, indent=1, sort_keys=True)
        f.write('\n')


def locked_rooms():
    return {int(k): v for k, v in load().get('rooms', {}).items()}


def snapshot(rp, trims):
    """The part of a room's patches that ends up on the disc / in the Lua table."""
    return {'events': [{'off': e['off'], 'expect': e['expect'], 'new': e['new'], 'note': e.get('note', '')}
                       for e in rp['events']],
            'text': [list(t) for t in rp['text']],
            'trims': [[m, o.hex(), n.hex()] for m, o, n in trims]}


def as_plan(entry):
    """Locked entry -> the room_patches() shape the build uses."""
    return {'events': [dict(e) for e in entry['events']],
            'text': [tuple(t) for t in entry['text']], 'generated': [], 'locked': True}


def _span(e):
    n = bytes.fromhex(e['new']); a = e['off']; b = a + len(n)
    if len(n) >= 3 and n[-3] == 0x01:
        b = max(b, n[-2] | n[-1] << 8)
    return a, b


def amend(entry, current):
    """A locked room with a few patches changed on purpose ("amend"), e.g. a
    later scene in a room an earlier section already locked (map 78: section 1's
    Termina Kid scene, section 2's Glenn scene). Only the patches at the
    amended offsets come from the current build; every other patch, text box
    and choice trim stays exactly as tested, so the earlier scene can't change.
    Locked patches that overlap an amended one give way to it."""
    want = {int(o, 16) for o in entry.get('amend', [])}
    new = [dict(e) for e in current['events'] if e['off'] in want]
    spans = [_span(e) for e in new]
    over = lambda a, b: any(a < y and x < b for x, y in spans)
    keep = [dict(e) for e in entry['events'] if not over(*_span(e))]
    text = [tuple(t) for t in entry['text'] if not over(t[0], t[0] + t[1] + 1)]
    return {'events': sorted(keep + new, key=lambda e: e['off']), 'text': text, 'generated': [],
            'locked': True, 'amended': sorted(want)}


def as_trims(entry):
    return [(m, bytes.fromhex(o), bytes.fromhex(n)) for m, o, n in entry.get('trims', [])]


def digest(snap):
    """Short fingerprint of a room's patches (events ignore their notes)."""
    core = {'e': [(e['off'], e['expect'], e['new']) for e in snap['events']],
            't': snap['text'], 'm': snap['trims']}
    return hashlib.sha1(json.dumps(core, sort_keys=True).encode()).hexdigest()[:12]


def drift(entry, current):
    """Plain-language list of how the current rules differ from a locked room."""
    out = []
    le = {e['off']: e for e in entry['events']}; ce = {e['off']: e for e in current['events']}
    for off in sorted(set(le) | set(ce)):
        a, b = le.get(off), ce.get(off)
        if a and not b: out.append('%04X: locked patch would be dropped (%s)' % (off, a.get('note', '')))
        elif b and not a: out.append('%04X: new patch would be added (%s)' % (off, b.get('note', '')))
        elif (a['expect'], a['new']) != (b['expect'], b['new']):
            out.append('%04X: patch would change (%s)' % (off, b.get('note', '')))
    lt = set(map(tuple, entry['text'])); ct = set(map(tuple, current['text']))
    if lt - ct: out.append('%d text box(es) would be shown again: %s' % (len(lt - ct), ', '.join('%04X' % p for p, _ in sorted(lt - ct))))
    if ct - lt: out.append('%d more text box(es) would be removed: %s' % (len(ct - lt), ', '.join('%04X' % p for p, _ in sorted(ct - lt))))
    if [tuple(x) for x in entry.get('trims', [])] != [tuple(x) for x in current['trims']]:
        out.append('choice trims would change')
    return out


def lock(fids, rooms, why, room_patches, msg_trims):
    lk = load(); done = []
    for fid in fids:
        if fid not in rooms:
            continue
        rp = room_patches(fid, rooms[fid]['script'], rooms[fid].get('msgs'))
        if not rp:
            continue
        old = lk['rooms'].get(str(fid))
        if old and old.get('amend'):
            rp = amend(old, rp)       # re-lock an amended room: tested bytes + the amended patches only
        snap = snapshot(rp, msg_trims(rooms, fid))
        snap.update({'map': (fid - 368) // 3, 'locked': time.strftime('%Y-%m-%d'), 'why': why})
        lk['rooms'][str(fid)] = snap; done.append(fid)
    save(lk)
    return done
