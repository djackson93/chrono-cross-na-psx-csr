"""Best-guess labels for every entity of every room (python -m csr.autolabel).

Writes guesses into csr/labels.json with status "guessed" and a note saying
what the guess rests on. Labels that are already there (anyone's, confirmed or
guessed by hand) are never changed; run with --redo to replace only the
labels this tool wrote before (their note starts with "auto:").

How it decides, strongest evidence first:
  - who speaks: every message starts with the speaker's name ("{Kid}:",
    "Old Man:"); CHARACTER_DIALOG (E3) names the speaking entity, a plain
    DIALOG (E0) belongs to the entity whose script shows it;
  - SETUP_PC (0E FD/FE/FF) = party member 1/2/3; SETUP_NPC (0F) = a model;
  - developer leftovers (the debug menu many rooms still carry);
  - what its scripts do: start a scene (DISABLE_CONTROLS + running other
    entities' scripts), move the camera, change room, give an item, only
    show other characters' lines, only play sound.
"""
import argparse
import json
import os
import re
from collections import Counter

from .knowledge import decode_text, NAMES
from .script import pretty, u16

HERE = os.path.dirname(os.path.abspath(__file__))
LABELS = os.path.join(HERE, 'labels.json')

DEBUG_WORDS = ('DUMMY', 'MAP NO', 'Map no', '{number input}', 'Current values', 'Max is', 'Set rot',
               'Scale what', 'DEBUG', 'Debug', 'debug')
REAL = set(NAMES.values())
SLOT = {0xFD: 1, 0xFE: 2, 0xFF: 3}
CAMERA_OPS = ('SET_CAMERA_POSITION', 'WAIT_CAMERA', 'CAMERA_op5C')
SOUND_OPS = ('PLAY_SOUNDFX', 'PLAY_SONG', 'MUSIC_VOLUME')
QUIET = ('STOP', 'RETURN', 'JUMP', 'IF_JUMP', 'WAIT', 'STOP_SCRIPT_EXEC', 'op3A', 'op59')


def speaker_of(msg):
    """'Kid' from '{Kid}:\\nOi...'; 'party member 2' from '{18 01}:'; None if no name line."""
    if msg is None:
        return None
    line = decode_text(msg).split('\n')[0]
    line = re.sub(r'\{(colour|pause) \d+\}', '', line).strip()
    if not line.endswith(':') or len(line) > 34:
        return None
    name = line[:-1].strip()
    m = re.fullmatch(r'\{18 0([0-2])\}', name)
    if m:
        return 'party member %d' % (int(m.group(1)) + 1)
    name = re.sub(r'\{([A-Za-z]+)\}', r'\1', name)
    if '{' in name or '<' in name or not name:
        return None
    return name


def is_debug(msg):
    t = decode_text(msg) if msg is not None else ''
    return any(w in t for w in DEBUG_WORDS)


def is_notice(msg):
    return bool(msg) and msg[0] in (0x1B, 0x1C)


def entity_facts(room, msgs):
    """Per entity: what its own code does, and the lines it speaks."""
    c = room.code
    F = {e: {'ops': Counter(), 'said': Counter(), 'shows': Counter(), 'debug': 0, 'notice': [],
             'rooms': [], 'calls': set(), 'setup': None, 'n': 0, 'talk': False, 'touch': False,
             'dc_slots': set(), 'plain': []}
         for e in range(room.ne)}
    for e in range(room.ne):
        t = room.tabs[e]
        F[e]['talk'] = bool(t[2]) and t[2] in room.ins and c[t[2]] not in (0x00, 0x0D)
        F[e]['touch'] = bool(t[3]) and t[3] in room.ins and c[t[3]] not in (0x00, 0x0D)

    starts = sorted((p, e, k) for e, t in enumerate(room.tabs) for k, p in enumerate(t) if p)

    def slot_at(q):
        best = None
        for p, e, k in starts:
            if p > q:
                break
            best = k
        return best

    def msg(i):
        return msgs[i] if 0 <= i < len(msgs) else None

    for q in sorted(room.ins):
        e = room.entity_at_fast(q)
        if e is None or e not in F:
            continue
        f = F[e]
        op = c[q]
        name = pretty(c, q).split('(')[0].split(' ')[0]
        f['ops'][name] += 1
        f['n'] += 1
        if op == 0x2C:
            f['dc_slots'].add(slot_at(q))
        if op == 0x0E and f['setup'] is None:
            f['setup'] = ('pc', c[q + 1])
        elif op == 0x0F and f['setup'] is None:
            f['setup'] = ('npc', c[q + 1])
        elif op == 0xE0:
            m = msg(u16(c, q + 1))
            if is_debug(m):
                f['debug'] += 1
            elif is_notice(m):
                f['notice'].append(decode_text(m)[:40])
            else:
                s = speaker_of(m)
                if s:
                    f['said'][s] += 1
                elif m:
                    f['plain'].append(decode_text(m))
        elif op == 0xE3:
            who = c[q + 1]
            who = e if who == 0xFB else who
            m = msg(u16(c, q + 2))
            s = speaker_of(m)
            if is_debug(m):
                f['debug'] += 1
            elif s:
                f['shows'][s] += 1
                if who in F:
                    F[who]['said'][s] += 1
        elif op == 0x5A:
            f['rooms'].append(u16(c, q + 1) & 0x7FFF)
        elif op in (0x07, 0x08, 0x09):
            tgt = c[q + 1]
            if tgt != e and tgt != 0xFB:
                f['calls'].add(tgt)
    return F


def director_name(f):
    when = sorted(x for x in f['dc_slots'] if x is not None)
    if not when:
        return 'Scene Director'
    k = when[0]
    return 'Scene Director (%s)' % ('on entering' if k <= 1 else 'when talked to' if k == 2 else
                                    'when touched' if k == 3 else 'called by another script')


def guess(e, f, room):
    """(name, note) for one entity, or None when there's nothing to go on."""
    ops = f['ops']
    said = f['said']
    setup = f['setup']
    real = sum(v for k, v in ops.items() if k not in QUIET)
    others = set(f['shows']) - set(said)

    if setup and setup[0] == 'pc' and setup[1] in SLOT:
        k = SLOT[setup[1]]
        return ('Party Member %d%s' % (k, ' (Serge)' if k == 1 else ''),
                'SETUP_PC %02X = party slot %d: whoever is in that slot of your party' % (setup[1], k))
    if f['debug'] and not said and f['debug'] >= max(1, sum(f['shows'].values())):
        return ('Debug Menu (developer leftover)', '%d debug-menu messages (map number, values...)' % f['debug'])
    if said:
        best = max(said.values())
        tops = [s_ for s_, v in said.items() if v == best]
        top = next((s_ for s_ in tops if s_ in REAL), tops[0])
        n = best
        name = top[0].upper() + top[1:]
        if setup and setup[0] == 'npc':
            extra = ''
        elif setup and setup[0] == 'pc':
            extra = ' (party body)'
        else:
            extra = ''
        note = 'speaks %d line(s) as "%s"' % (n, top)
        if len(said) > 1:
            note += '; also as ' + ', '.join('"%s"' % s for s, _ in said.most_common()[1:4])
        if not setup:
            extra = ' (no model - lines only)'
            note += '; has no model of its own: a stand-in, or its lines are shown through it'
        return (name + extra, note)
    if setup and setup[0] == 'npc':
        if e in room.non_characters():
            if f['rooms']:
                return ('Door / Exit Object (to map %s)' % '/'.join(map(str, sorted(set(f['rooms'])))),
                        'has a model, never acts like a character, changes room')
            return ('Object', 'has a model (SETUP_NPC %02X) but never talks, poses or animates like a character - '
                              'door, lift, effect, prop' % setup[1])
        if f['notice']:
            return ('NPC (gives an item)', 'has a model; shows an item / system notice box')
        if f['plain'] and f['talk']:
            first = re.sub(r'\{(pause|colour) \d+\}|<[0-9a-f]{2}>', '', f['plain'][0]).replace('\n', ' ')
            return ('Townsperson', 'talks when you speak to it (no name shown): "%s"' % ' '.join(first.split())[:70])
        acted = any(room.code[q] == 0xA9 and room.code[q + 1] == e for q in room.ins)
        return ('NPC (silent)', 'has a model (SETUP_NPC %02X), never speaks%s' %
                (setup[1], '; other scripts play animations on it' if acted else ''))
    # no model of its own
    if f['notice'] and (f['talk'] or f['touch']):
        return ('Item Pickup / Chest', 'shows an item / system notice box when you %s it' % ('touch' if f['touch'] else 'check'))
    if ops['DISABLE_CONTROLS'] and (f['calls'] or f['shows']):
        note = 'turns control off and runs other entities\' scripts (%s)' % ', '.join(
            '%02X' % x for x in sorted(f['calls'])[:8])
        if f['rooms']:
            note += '; ends by changing room to map %s' % '/'.join(map(str, sorted(set(f['rooms']))))
        return (director_name(f), note)
    if f['shows'] and not real - sum(ops[k] for k in ('DIALOG', 'CHARACTER_DIALOG', 'WAIT_DIALOG', 'CHOICE',
                                                       'SETUP_DIALOG_WINDOW') if k in ops) > 3:
        top = f['shows'].most_common(1)[0][0]
        return ('Scene Helper (%s\'s lines)' % top, 'only shows dialogue: %s' % ', '.join(
            '"%s" x%d' % kv for kv in f['shows'].most_common(3)))
    if f['rooms'] and f['touch']:
        return ('Exit / Loading Zone (to map %s)' % '/'.join(map(str, sorted(set(f['rooms'])))),
                'changes room%s' % (' when touched' if f['touch'] else ''))
    cam = sum(ops[k] for k in CAMERA_OPS)
    if cam and cam * 2 >= real:
        return ('Camera Helper', 'mostly camera moves (%d of %d instructions)' % (cam, real))
    snd = sum(ops[k] for k in SOUND_OPS)
    if snd and snd * 2 >= real:
        return ('Sound / Music Helper', 'mostly sound and music (%d of %d instructions)' % (snd, real))
    if f['calls'] and ops['DISABLE_CONTROLS']:
        return (director_name(f), 'turns control off and runs other entities\' scripts')
    if f['rooms'] and not f['calls'] and real <= 12:
        return ('Room Change Helper (to map %s)' % '/'.join(map(str, sorted(set(f['rooms'])))),
                'changes room when something else tells it to')
    if f['shows']:
        top = f['shows'].most_common(1)[0][0]
        return ('Scene Helper (%s\'s lines)' % top, 'shows dialogue and does other scene work')
    if real == 0:
        return ('Unused (empty)', 'its scripts do nothing')
    if snd and ops['SET_SCREEN_RGB']:
        return ('Scene Helper (Music, Fade)', 'plays the room music and fades the screen')
    if ops['SET_SCREEN_RGB'] or ops['ENABLE_BACKGROUND_LAYER'] or ops['DISABLE_BACKGROUND_LAYER']:
        return ('Scene Helper (screen/background)', 'fades or switches background layers')
    if f['calls']:
        return ('Scene Helper', 'runs other entities\' scripts')
    if ops['PLAY_SONG'] or ops['MUSIC_VOLUME']:
        return ('Scene Helper (Music)', 'plays or fades the music')
    if f['plain']:
        first = re.sub(r'\{(pause|colour) \d+\}|<[0-9a-f]{2}>', '', f['plain'][0]).replace('\n', ' ')
        return ('Scene Helper (text, no speaker name)', 'shows text such as: "%s"' % ' '.join(first.split())[:70])
    top = ', '.join(k for k, _ in ops.most_common() if k not in QUIET)[:90]
    return ('Unknown', 'not sure yet; its scripts mostly use: ' + (top or 'nothing much'))


def label_disc(rooms, msgs_of):
    """{file: {entity: (name, note)}} for every room given."""
    from .events import Room
    out = {}
    for fid in sorted(rooms):
        try:
            room = Room(rooms[fid])
        except Exception:
            continue
        msgs = msgs_of(fid)
        F = entity_facts(room, msgs)
        lab = {}
        for e in range(room.ne):
            g = guess(e, F[e], room)
            if g:
                lab[e] = g
        # several scene directors in one room: number them by their first script
        seen = Counter(n for n, _ in lab.values() if n.startswith('Scene Director'))
        k = Counter()
        for e in sorted(lab):
            n = lab[e][0]
            if seen.get(n, 0) > 1:
                k[n] += 1
                lab[e] = ('%s %d' % (n, k[n]), lab[e][1])
        out[fid] = lab
    return out


def merge(labels, guesses, redo=False):
    """Add guesses to labels.json data without touching anyone's own labels."""
    added = kept = 0
    rooms = labels.setdefault('rooms', {})
    for fid, lab in guesses.items():
        r = rooms.setdefault(str(fid), {})
        ents = r.setdefault('entities', {})
        for e, (name, note) in lab.items():
            cur = ents.get(str(e))
            if cur and not (redo and cur.get('note', '').startswith('auto:')):
                kept += 1
                continue
            ents[str(e)] = {'name': name, 'note': 'auto: ' + note, 'status': 'guessed'}
            added += 1
        if not ents:
            del r['entities']
        if not r:
            del rooms[str(fid)]
    return added, kept


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('disc', help='Chrono Cross disc image (.bin)')
    ap.add_argument('--redo', action='store_true', help='replace labels this tool wrote before')
    ap.add_argument('--dry', action='store_true', help='print, do not write labels.json')
    a = ap.parse_args()
    from .disc import Disc
    from . import build, msgtext
    d = Disc(a.disc)
    R = build.extract_rooms(d)
    cache = {}

    def msgs_of(fid):
        if fid not in cache:
            full = d.read_file(fid)
            n = int.from_bytes(full[0:4], 'little')
            offs = [int.from_bytes(full[4 + 4 * i:8 + 4 * i], 'little') for i in range(n + 1)]
            sec = msgtext.room_section(full, offs)
            cache[fid] = msgtext.messages(sec)[1] if sec else []
        return cache[fid]

    G = label_disc({f: R[f]['script'] for f in R}, msgs_of)
    if a.dry:
        for f, lab in G.items():
            for e, (n, note) in sorted(lab.items()):
                print('map %d file %d  %2d  %-40s %s' % ((f - 368) // 3, f, e, n, note))
        return
    labels = json.load(open(LABELS, encoding='utf-8'))
    added, kept = merge(labels, G, a.redo)
    with open(LABELS, 'w', encoding='utf-8') as fh:      # same layout as the editor writes
        json.dump(labels, fh, indent=1, sort_keys=True, ensure_ascii=False)
        fh.write('\n')
    print('%d labels added, %d existing labels left as they were' % (added, kept))
    print('===== DONE =====')


if __name__ == '__main__':
    main()
