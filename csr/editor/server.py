"""Scene editor: a small local web server + one page (index.html).

    python -m csr.editor --disc1 "Chrono Cross (Disc 1).bin" [--lua-dir "D:/Chrono Cross Stuff/Lua"]

Opens http://127.0.0.1:8765 in your browser. Only listens on your own
computer. Standard library only.

What it reads: your disc image (never written), csr/*.py, csr/knowledge.json.
What it writes: csr/editor_patches.json (your edits), csr/editor/config.json
(remembered paths), and, if you set --lua-dir: the built table there and
bridge commands in its bridge folder.
"""
import argparse
import importlib
import copy
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
CSR = os.path.dirname(HERE)
REPO = os.path.dirname(CSR)
CONFIG = os.path.join(HERE, 'config.json')
EDITS = os.path.join(CSR, 'editor_patches.json')
LABELS = os.path.join(CSR, 'labels.json')     # shared who's-who: entity + script labels
GITHUB = 'https://github.com/djackson93/chrono-cross-na-psx-csr'
PICS = os.path.join(HERE, 'room_pics')      # screenshots of rooms (local only, not in git)
BGS = os.path.join(HERE, 'backgrounds')     # backgrounds rendered from the disc (local only, not in git)


def room_bg(mp):
    """Path of map mp's background rendered from disc 1 (made on first use), or None."""
    path = os.path.join(BGS, '%d.png' % mp)
    if os.path.exists(path):
        return path
    if os.path.exists(path + '.none'):
        return None
    os.makedirs(BGS, exist_ok=True)
    try:
        from .. import bgextract
        ok = bgextract.save_png(STATE['disc'], mp, path)
    except Exception:                 # never let a picture problem stop the room opening
        ok = False
    if not ok:
        if os.path.exists(path):
            os.remove(path)
        open(path + '.none', 'w').close()
        return None
    return path


def save_label(body):
    """Set (or clear, with an empty name) an entity's label and its scripts' labels."""
    fid, e = str(int(body['file'])), int(body['entity'])
    lab = labels_load()
    room = lab.setdefault('rooms', {}).setdefault(fid, {})
    ents, scr = room.setdefault('entities', {}), room.setdefault('scripts', {})
    name = (body.get('name') or '').strip()
    if name:
        ents[str(e)] = {'name': name, 'status': body.get('status') if body.get('status') in ('confirmed', 'guessed') else 'guessed',
                        'note': (body.get('note') or '').strip()}
    else:
        ents.pop(str(e), None)
    for slot, v in (body.get('scripts') or {}).items():
        key = '%d.%d' % (e, int(slot))
        n = (v.get('name') or '').strip()
        if n:
            note = v['note'] if 'note' in v else scr.get(key, {}).get('note', '')
            scr[key] = {'name': n, 'note': (note or '').strip()}
        else:
            scr.pop(key, None)
    for k in ('entities', 'scripts'):
        if not room[k]:
            del room[k]
    if not room:
        del lab['rooms'][fid]
    labels_save(lab)
    STATE['cache'].pop(int(fid), None)       # the room view holds labels: rebuild it
    for r in STATE['rooms']:
        if r['file'] == int(fid):
            r['labels'] = label_text(int(fid))
    return {'ok': True}


LOCKED_MSG = ('Room file %d is locked: it passed a play-test, so the build uses its tested patches and '
              'ignores changes. To change it: python -m csr.lock --unlock FILE, then rebuild and re-test.')


def _safe_bg(mp):
    try:
        return room_bg(mp) is not None
    except Exception:
        return False


from .. import knowledge, locks, msgtext
from ..disc import Disc
from ..script import RoomScript, length, pretty, u16
from ..sszl import decompress
from .. import hand_patches, patches, events

LOCK = threading.Lock()
STATE = {'disc': None, 'cfg': {}, 'rooms': [], 'scan': 0.0, 'unknown_counts': {}, 'cache': {}}

SLOTS = ['INIT', 'UPDATE', 'TALK', 'TOUCH']
SLOT_HELP = ['runs when the room loads', 'runs every frame', 'runs when you press X on it',
             'runs when you walk into it']

# Instructions whose effect lasts (skipping them changes the game). Used for warnings.
LASTING = {0x6C: 'story counter', 0x71: 'flag bit', 0x72: 'flag bit', 0xBB: 'item', 0xBD: 'item',
           0x7B: 'party', 0x7D: 'party', 0x96: 'roster', 0x97: 'roster', 0xC9: 'battle',
           0x5A: 'room change', 0xE1: 'choice box', 0x2B: 'controls on', 0x88: 'music',
           0x8A: 'wait for music', 0xC0: 'animation release', 0x36: 'visibility', 0x84: 'party split',
           0x85: 'party split', 0x86: 'party regroup', 0xB2: 'lineup', 0xD9: 'character model',
           0xDC: 'room after movie'}
LASTING_FE = {0x4A: 'naming screen', 0x5B: 'party screen', 0x1D: 'music volume'}


# ---------------------------------------------------------------- helpers
def ask_for_disc():
    """First run without a saved disc: a file picker (tkinter ships with Python on Windows)."""
    try:
        import tkinter
        from tkinter import filedialog
        root = tkinter.Tk(); root.withdraw(); root.attributes('-topmost', True)
        path = filedialog.askopenfilename(title='Pick your Chrono Cross (USA) Disc 1 .bin (the original, not the CSR one)',
                                          filetypes=[('Disc image', '*.bin'), ('All files', '*.*')])
        root.destroy()
        return os.path.abspath(path) if path else None
    except Exception:
        return None


def cfg_save():
    json.dump(STATE['cfg'], open(CONFIG, 'w'), indent=1)


_LAB = {'mtime': None, 'data': None}


def labels_load():
    """labels.json, re-read only when the file changes (it is large: every entity of the disc)."""
    if os.path.exists(LABELS):
        try:
            mt = os.path.getmtime(LABELS)
            if _LAB['mtime'] != mt:
                _LAB['data'], _LAB['mtime'] = json.load(open(LABELS, encoding='utf-8')), mt
            return copy.deepcopy(_LAB['data'])
        except ValueError:
            pass
    return {'rooms': {}}


def labels_save(lab):
    # one line per field, sorted: keeps merges between people simple
    with open(LABELS, 'w', encoding='utf-8') as f:
        json.dump(lab, f, indent=1, sort_keys=True, ensure_ascii=False)
        f.write('\n')


def room_labels(fid):
    return labels_load().get('rooms', {}).get(str(fid), {})


def label_text(fid):
    """All label names of a room in one string, for the room search."""
    r = room_labels(fid)
    return ' '.join([e.get('name', '') for e in r.get('entities', {}).values()] +
                    [x.get('name', '') for x in r.get('scripts', {}).values()])


def edits_load():
    if os.path.exists(EDITS):
        return json.load(open(EDITS))
    return {}


def edits_save(ed):
    for k in ('hand', 'disabled', 'untouched', 'room_names'):
        ed.setdefault(k, {})
    ed.setdefault('off_rooms', [])
    json.dump(ed, open(EDITS, 'w'), indent=1, sort_keys=True)
    # make the build modules see the change
    global hand_patches, patches
    hand_patches = importlib.reload(hand_patches)
    patches = importlib.reload(patches)
    STATE['cache'].clear()


def room_files(fid):
    d = STATE['disc']
    full = d.read_file(fid)
    n = int.from_bytes(full[0:4], 'little')
    if not 4 <= n < 64:
        return None
    offs = [int.from_bytes(full[4 + 4 * i:8 + 4 * i], 'little') for i in range(n + 1)]
    data = decompress(full[offs[3]:offs[4]])
    return full, offs, data


def scan_rooms():
    """Background: list every room with a valid script + count unknown opcodes."""
    out, unk = [], {}
    names = edits_load().get('room_names', {})
    for m in range(0, 1300):
        fid = 368 + 3 * m
        try:
            r = room_files(fid)
            if not r:
                continue
            rs = RoomScript(r[2])
            if not rs.valid() or len(rs.code) < 16:
                continue
        except Exception:
            continue
        for seg in rs.segments():
            for p in seg:
                i = knowledge.info(rs.code, p)
                if i['status'] == 'unknown':
                    key = ('FE ' if i['table'] == 'fe' else '') + i['op']
                    unk[key] = unk.get(key, 0) + 1
        out.append({'map': m, 'file': fid, 'entities': rs.ne, 'name': names.get(str(fid), ''), 'labels': label_text(fid)})
        STATE['scan'] = m / 1300.0
    with LOCK:
        STATE['rooms'] = out
        STATE['unknown_counts'] = unk
        STATE['scan'] = 1.0


PARTY_IDS = {0x80: 'party slot 1', 0x81: 'party slot 2', 0x82: 'party slot 3'}


def who_names(text, room, off, ent_labels):
    """'entity 80' -> 'entity 80 (party slot 1 = Entity 1)', 'entity FB' -> 'entity FB (self = Entity 9 · label)',
    'entity 05' -> 'entity 05 (Macha)' when labelled. Makes the stand-in numbers readable."""
    party = sorted(room.pc_entities)
    def name(e):
        lab = ent_labels.get(str(e), {}).get('name', '')
        return 'Entity %d%s' % (e, ' · \u27e6' + lab + '\u27e7' if lab else '')
    def sub(m):
        v = int(m.group(1), 16)
        if v in PARTY_IDS:
            k = v - 0x80
            return '%s (%s%s)' % (m.group(0), PARTY_IDS[v], ' = ' + name(party[k]) if k < len(party) else '')
        if v == 0xFB:
            return '%s (self = %s)' % (m.group(0), name(room.entity_at_fast(off)))
        if v in (0xFC, 0xFD, 0xFE, 0xFF):
            return '%s (party/group? not decoded yet)' % m.group(0)
        lab = ent_labels.get(str(v), {}).get('name', '')
        return '%s (\u27e6%s\u27e7)' % (m.group(0), lab) if lab else m.group(0)
    return re.sub(r'entity ([0-9A-Fa-f]{2})\b', sub, text)


def room_view(fid):
    if fid in STATE['cache']:
        return STATE['cache'][fid]
    ent_labels = room_labels(fid).get('entities', {})
    full, offs, data = room_files(fid)
    rs = RoomScript(data)
    sec = msgtext.room_section(full, offs)
    _, M = msgtext.messages(sec) if sec else (None, [])
    room = events.Room(rs)
    rp = patches.room_patches(fid, data, sec) or {'events': [], 'text': [], 'generated': []}
    ed = edits_load()
    ed_offs = {int(o, 16) for o, *_ in ed.get('hand', {}).get(str(fid), [])}
    hand_offs = {o for o, *_ in hand_patches.HAND.get(fid, [])}
    gen_by_off = {g['off']: g for g in rp.get('generated', [])}
    plist = []
    spans = []
    for e in rp['events']:
        n = len(bytes.fromhex(e['new']))
        if e['off'] in hand_offs:
            kind = 'editor' if e['off'] in ed_offs else 'hand'
        elif e['off'] in gen_by_off:
            kind = 'generated'
        else:
            kind = 'movie'
        end = e['off'] + n
        g = gen_by_off.get(e['off'])
        if g and g['K'] > end:
            end = g['K']
        nb = bytes.fromhex(e['new'])
        if kind != 'generated':
            q = 0                          # a forward JUMP in the patch skips up to its target
            while q < len(nb):
                ln = length(nb + b'\x00' * 12, q)
                if not ln:
                    break
                if nb[q] == 0x01 and q + 3 <= len(nb):
                    t = nb[q + 1] | nb[q + 2] << 8
                    if e['off'] + q < t < e['off'] + 0x2000:
                        end = max(end, t)
                    break
                q += ln
        spans.append((e['off'], end, kind))
        plist.append({'off': e['off'], 'end': end, 'kind': kind, 'note': e.get('note', ''),
                      'orig': e['expect'], 'new': e['new']})
    text_offs = {p for p, l in rp['text']}
    # all instructions, by script segment
    starts = sorted((p, e, s) for e, t in enumerate(rs.tabs) for s, p in enumerate(t) if p)
    slot_at = {}
    for p, e, s in starts:
        slot_at.setdefault(p, []).append((e, s))
    lines = []
    ptrs = sorted({p for p, _, _ in starts if p < len(rs.code)}) + [len(rs.code)]
    for a, b in zip(ptrs, ptrs[1:]):
        p = a
        while p < b:
            n = length(rs.code, p)
            ok = n is not None and p + n <= len(rs.code)
            if not ok:
                n = 1
            c = rs.code[p]
            inf = knowledge.info(rs.code, p) if ok else {'name': '??', 'status': 'unknown', 'desc': 'could not decode (unknown length)', 'table': 'main', 'op': '%02X' % c}
            it = {'off': p, 'len': n, 'hex': rs.code[p:p + n].hex(' '), 'text': who_names(pretty(rs.code, p), room, p, ent_labels) if ok else '?? undecodable',
                  'name': inf['name'], 'status': inf['status'], 'op': ('FE ' if inf['table'] == 'fe' else '') + inf['op'],
                  'ent': room.entity_at(p)}
            flags = []
            if p in text_offs:
                flags.append('text')
            for s0, s1, kind in spans:
                if s0 <= p < s1:
                    flags.append(kind)
            if p in room.mech:
                flags.append('machinery')
            if p in room.targets and room.targets[p]:
                it['from'] = sorted(room.targets[p])
            if p in slot_at:
                it['slots'] = slot_at[p]
            if ok and c in (0xE0, 0xE3, 0xE4):
                m = u16(rs.code, p + (1 if c == 0xE0 else 2))
                if m < len(M):
                    it['msg'] = knowledge.decode_text(M[m])
            if ok and c in LASTING:
                it['lasting'] = LASTING[c]
            if ok and c == 0xFE and rs.code[p + 1] in LASTING_FE:
                it['lasting'] = LASTING_FE[rs.code[p + 1]]
            if ok and c == 0x5E and p + 1 < len(rs.code) and rs.code[p + 1] == 0x01:
                it['lasting'] = 'camera back to player'
            if ok and 0x10 <= c <= 0x21 and u16(rs.code, p + 1) < 0x400:
                it['lasting'] = 'global variable %04X' % u16(rs.code, p + 1)
            it['flags'] = flags
            lines.append(it)
            p += n
    ents = []
    rl = room_labels(fid)
    for e, t in enumerate(rs.tabs):
        lab = rl.get('entities', {}).get(str(e), {})
        ents.append({'id': e, 'object': e in room.object_entities, 'pc': e in room.pc_entities,
                     'label': lab.get('name', ''), 'label_status': lab.get('status', ''), 'label_note': lab.get('note', ''),
                     'untouched': e in hand_patches.UNTOUCHED.get(fid, set()),
                     'slots': [{'slot': s, 'name': SLOTS[s] if s < 4 else 'script %d' % s,
                                'help': SLOT_HELP[s] if s < 4 else 'started by other scripts (07/09)', 'off': p,
                                'label': rl.get('scripts', {}).get('%d.%d' % (e, s), {}).get('name', ''),
                                'label_note': rl.get('scripts', {}).get('%d.%d' % (e, s), {}).get('note', '')}
                               for s, p in enumerate(t) if p]})
    v = {'file': fid, 'map': (fid - 368) // 3, 'entities': ents, 'lines': lines, 'patches': plist,
         'disabled': sorted(hand_patches.DISABLED.get(fid, set())), 'off': fid in hand_patches.OFF_ROOMS,
         'name': ed.get('room_names', {}).get(str(fid), ''),
         'pic': os.path.exists(os.path.join(PICS, '%d.png' % ((fid - 368) // 3))),
         'bg': _safe_bg((fid - 368) // 3),
         'locked': locks.locked_rooms().get(fid)}
    STATE['cache'][fid] = v
    return v


def proposal(fid, kind, start, end):
    """New bytes for a helper action over [start, end). Returns dict or error."""
    _, _, data = room_files(fid)
    rs = RoomScript(data)
    code = rs.code
    room = events.Room(rs)
    orig = code[start:end]
    n = end - start
    warn = []
    if kind == 'nop':
        new = b'\x0c' * n
    elif kind == 'jump':
        if n < 3:
            return {'error': 'select at least 3 bytes (one JUMP is 3 bytes)'}
        new = b'\x0c' * (n - 3) + bytes([0x01, end & 0xFF, end >> 8])
    elif kind == 'teleport':
        c, sub = code[start], code[start + 1]
        if c in (0x42, 0x43) and sub == 0:
            tp = b'\x25' + bytes(code[start + 2:start + 6]) + b'\xc0\x00\x80'
        elif c in (0x3F, 0x40) and sub == 0:
            tp = b'\x26' + bytes(code[start + 2:start + 8]) + b'\xe0'
        else:
            return {'error': 'select a walk instruction (42/43/3F/40 with 00) and its wait'}
        if len(tp) > n:
            return {'error': 'selection too short for a teleport (%d bytes needed)' % len(tp)}
        new = tp + b'\x0c' * (n - len(tp))
    else:
        return {'error': 'unknown action'}
    # keep an end instruction at the very end of the selection
    if orig and orig[-1] in (0x00, 0x0D) and kind != 'jump' and new[-1] != orig[-1]:
        new = new[:-1] + bytes([orig[-1]])
    # warnings
    p = start
    while p < end:
        m = length(code, p) or 1
        c = code[p]
        what = LASTING.get(c) or (LASTING_FE.get(code[p + 1]) if c == 0xFE else None)
        if c == 0x5E and code[p + 1] == 0x01:
            what = 'camera back to player'
        if 0x10 <= c <= 0x21 and u16(code, p + 1) < 0x400:
            what = 'global variable %04X' % u16(code, p + 1)
        if c in (0x07, 0x08, 0x09) and code[p + 1] in room.object_entities:
            what = 'starts machinery (entity %02X)' % code[p + 1]
        if p in room.mech:
            what = what or 'machinery animation'
        if what and kind != 'teleport':
            warn.append('%04X  %s: %s' % (p, pretty(code, p), what))
        p += m
    inside = [t for t in room.targets if start < t < end and any(not (start <= s < end) for s in room.targets[t])]
    if inside:
        warn.append('jumps from elsewhere land inside the selection at %s - check those paths' %
                    ', '.join('%04X' % t for t in inside))
    bad = patches.walk_check(new.hex(), start)
    if bad:
        warn.append('build check: ' + bad)
    return {'off': start, 'orig': orig.hex(), 'new': new.hex(), 'warnings': warn}


def bridge_dir():
    d = STATE['cfg'].get('lua_dir')
    return os.path.join(d, 'bridge') if d else None


def bridge_send(lines):
    bd = bridge_dir()
    if not bd:
        return {'error': 'set the Lua folder first (Settings)'}
    cid = 'ed%d' % int(time.time() * 10)
    open(os.path.join(bd, 'cmd.txt'), 'w').write('\n'.join(['id ' + cid] + lines) + '\n')
    return {'id': cid}


IDLE_OPS = {0x00: 'idle (STOP)', 0x3B: 'finished (STOP_SCRIPT_EXEC)', 0x0B: 'idle (UPDATE_CHARACTER_AND_STOP)'}
SLOT_NAME = {0: 'INIT', 1: 'UPDATE', 2: 'TALK', 3: 'TOUCH'}


def running():
    """What each character's script is doing right now, from the bridge's
    status.txt (written by cc_bridge.lua every second, or frozen while paused)."""
    bd = bridge_dir()
    st = os.path.join(bd, 'status.txt') if bd else None
    if not st or not os.path.exists(st):
        return {'error': 'No bridge status yet. Set the Lua folder in Settings and run cc_bridge.lua in BizHawk.'}
    txt = open(st).read()
    age = time.time() - os.path.getmtime(st)
    try:
        head = txt.split('\n', 1)[0]
        mp = int(head.split('map', 1)[1].split()[0])
        frame = int(head.split('frame', 1)[1].split()[0])
        control = head.split('control', 1)[1].split()[0]
    except (IndexError, ValueError):
        return {'error': 'could not read status.txt'}
    pcs = {int(e): int(pc, 16) for e, pc in re.findall(r'(\d+):pc=([0-9A-Fa-f]+)', txt)}
    pos = {int(e): (int(x), int(z)) for e, x, z in re.findall(r'(\d+):pc=[0-9A-Fa-f]+ x=(-?\d+) z=(-?\d+)', txt)}
    fid = 368 + 3 * mp
    try:
        full, offs, data = room_files(fid)
    except Exception:
        return {'error': 'map %d is not a field room (world map, battle or menu?)' % mp, 'map': mp}
    rs = RoomScript(data)
    sec = msgtext.room_section(full, offs)
    rp = patches.room_patches(fid, data, sec) or {'events': [], 'text': []}
    patched = RoomScript(patches.apply(data, rp)[0]).code
    code = rs.code
    labels = room_labels(fid).get('entities', {})
    out = []
    for e in range(rs.ne):
        pc = pcs.get(e)
        if pc is None or pc >= len(code):
            continue
        slot = max((s for s, p in enumerate(rs.tabs[e]) if p and p <= pc), key=lambda s: rs.tabs[e][s], default=None)
        changed = patched[pc:pc + 1] != code[pc:pc + 1]
        op = patched[pc]
        out.append({'id': e, 'label': labels.get(str(e), {}).get('name', ''), 'pc': pc,
                    'slot': slot, 'slot_name': SLOT_NAME.get(slot, 'script %s' % slot),
                    'slot_start': rs.tabs[e][slot] if slot is not None else None,
                    'ins': pretty(patched, pc), 'csr_patched': changed,
                    'busy': op not in IDLE_OPS, 'idle_why': IDLE_OPS.get(op, ''),
                    'x': pos.get(e, (None, None))[0], 'z': pos.get(e, (None, None))[1]})
    return {'map': mp, 'file': fid, 'frame': frame, 'control': control, 'age': age,
            'paused': age > 3, 'entities': out}


def bridge_map():
    bd = bridge_dir()
    st = os.path.join(bd, 'status.txt') if bd else None
    if not st or not os.path.exists(st):
        return None, None
    txt = open(st).read()
    try:
        m = int(txt.split('map', 1)[1].split()[0])
    except (IndexError, ValueError):
        m = None
    return m, time.time() - os.path.getmtime(st)


def capture_room(fid):
    """Screenshot BizHawk (must be in this room) and keep it as the room's picture."""
    mp = (fid - 368) // 3
    cur, age = bridge_map()
    if cur is None:
        return {'error': 'BizHawk bridge not found: set the Lua folder in Settings and run cc_bridge.lua'}
    if age is not None and age > 10:
        return {'error': 'BizHawk bridge is not running (status is %d s old)' % age}
    if cur != mp:
        return {'error': 'BizHawk is in map %d, not map %d. Walk into this room first.' % (cur, mp)}
    name = 'roompic_%d_%d' % (mp, int(time.time()))
    r = bridge_send(['shot ' + name])
    if 'error' in r:
        return r
    src = os.path.join(bridge_dir(), name + '.png')
    for _ in range(50):
        time.sleep(0.2)
        if os.path.exists(src) and os.path.getsize(src) > 0:
            time.sleep(0.2)
            os.makedirs(PICS, exist_ok=True)
            import shutil
            shutil.copy(src, os.path.join(PICS, '%d.png' % mp))
            try:
                os.remove(src)
            except OSError:
                pass
            STATE['cache'].pop(fid, None)
            return {'ok': True}
    return {'error': 'no screenshot came back (is a long bridge command still running?)'}


def build():
    disc = STATE['cfg']['disc1']
    r = subprocess.run([sys.executable, '-m', 'csr.build', '--disc1', disc, '--out', 'build', '--no-disc'],
                       cwd=REPO, capture_output=True, text=True)
    out = (r.stdout + r.stderr).strip().splitlines()[-6:]
    res = {'ok': r.returncode == 0, 'log': out}
    if r.returncode == 0 and STATE['cfg'].get('lua_dir'):
        import shutil
        shutil.copy(os.path.join(REPO, 'build', 'cc_csr_table.lua'), os.path.join(STATE['cfg']['lua_dir'], 'cc_csr_table.lua'))
        res['copied'] = True
        res['bridge'] = bridge_send(['reload_csr'])
    return res


def finding(body):
    op = body.get('op', '')
    title = 'Finding: opcode %s - %s' % (op, body.get('name', '') or 'new meaning')
    md = ('### Opcode\n%s\n\n### Suggested name\n%s\n\n### What it does\n%s\n\n'
          '### Arguments / length\n%s\n\n### Evidence (how you know)\n%s\n\n### Rooms where you saw it\n%s\n\n'
          '### knowledge.json entry\n```json\n"%s": {"name": "%s", "status": "%s", "desc": "%s", "source": "%s"}\n```\n') % (
        op, body.get('name', ''), body.get('desc', ''), body.get('args', ''), body.get('evidence', ''),
        body.get('rooms', ''), op.replace('FE ', ''), body.get('name', ''), body.get('status', 'guessed'),
        body.get('desc', '').replace('"', "'"), body.get('evidence', '').replace('"', "'")[:120])
    url = GITHUB + '/issues/new?' + urllib.parse.urlencode({'title': title, 'body': md, 'labels': 'finding'})
    return {'markdown': md, 'url': url}
    
def git_status():
    """Read-only: does editor_patches.json differ from what's on GitHub (origin/main)?"""
    rel = os.path.relpath(EDITS, REPO).replace(os.sep, '/')

    def git(*a):
        return subprocess.run(['git', *a], cwd=REPO, capture_output=True, text=True, timeout=10)
    try:
        if git('rev-parse', '--is-inside-work-tree').returncode != 0:
            return {'git': False}          # e.g. downloaded as a ZIP, not a clone
    except (OSError, subprocess.TimeoutExpired):
        return {'git': False}              # git not installed
    dirty = bool(git('status', '--porcelain', '--', rel).stdout.strip())
    unpushed = False
    if git('rev-parse', '--verify', '-q', 'origin/main').returncode == 0:
        unpushed = git('diff', '--quiet', 'origin/main', '--', rel).returncode == 1
    return {'git': True, 'changed': dirty or unpushed,
            'pr_url': GITHUB + '/edit/main/' + rel}

# ---------------------------------------------------------------- HTTP
class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, obj, code=200, ctype='application/json'):
        b = obj if isinstance(obj, (bytes, bytearray)) else json.dumps(obj).encode()
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(b)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = dict(urllib.parse.parse_qsl(u.query))
        try:
            if u.path == '/':
                page = open(os.path.join(HERE, 'index.html'), 'rb').read()
                if STATE['cfg'].get('theme') == 'dark':      # set before first paint: no white flash
                    page = page.replace(b'<html', b'<html data-theme="dark"', 1)
                return self.send(page, ctype='text/html; charset=utf-8')
            if u.path == '/api/git_status':
                return self.send(git_status())
            if u.path == '/api/edits_raw':
                return self.send(open(EDITS, 'rb').read() if os.path.exists(EDITS) else b'{}',
                                 ctype='text/plain; charset=utf-8')
            if u.path == '/api/rooms':
                return self.send({'rooms': STATE['rooms'], 'scan': STATE['scan'], 'cfg': STATE['cfg']})
            if u.path == '/api/room':
                return self.send(room_view(int(q['file'])))
            if u.path == '/api/op':
                op = q.get('op', '')
                tab, k = ('fe', op[3:]) if op.startswith('FE ') else ('main', op)
                return self.send(knowledge.lookup(tab, k))
            if u.path == '/api/unknowns':
                k = STATE['unknown_counts']
                top = sorted(k.items(), key=lambda x: -x[1])
                return self.send({'scan': STATE['scan'], 'ops': [{'op': a, 'count': b} for a, b in top]})
            if u.path == '/api/running':
                return self.send(running())
            if u.path == '/api/bridge/status':
                bd = bridge_dir()
                if not bd:
                    return self.send({'error': 'no Lua folder set'})
                st = open(os.path.join(bd, 'status.txt')).read() if os.path.exists(os.path.join(bd, 'status.txt')) else ''
                res = os.path.join(bd, 'results.txt')
                tail = open(res, errors='replace').read().splitlines()[-25:] if os.path.exists(res) else []
                return self.send({'status': st, 'results': tail, 'age': time.time() - os.path.getmtime(os.path.join(bd, 'status.txt')) if st else None})
            if u.path.startswith('/api/roombg/'):
                mp = int(os.path.basename(u.path).split('.')[0])
                path = room_bg(mp)
                if not path:
                    return self.send({'error': 'no background for this map'}, 404)
                return self.send(open(path, 'rb').read(), ctype='image/png')
            if u.path.startswith('/api/roompic/'):
                mp = int(os.path.basename(u.path).split('.')[0])
                return self.send(open(os.path.join(PICS, '%d.png' % mp), 'rb').read(), ctype='image/png')
            if u.path.startswith('/api/bridge/shot/'):
                name = os.path.basename(u.path.split('/')[-1])
                return self.send(open(os.path.join(bridge_dir(), name + '.png'), 'rb').read(), ctype='image/png')
            return self.send({'error': 'not found'}, 404)
        except Exception as e:
            return self.send({'error': '%s: %s' % (type(e).__name__, e)}, 500)

    def do_POST(self):
        n = int(self.headers.get('Content-Length', 0))
        try:
            body = json.loads(self.rfile.read(n) or b'{}')
        except ValueError:
            return self.send({'error': 'bad request'}, 400)
        p = self.path
        try:
            if p == '/api/propose':
                return self.send(proposal(int(body['file']), body['kind'], int(body['start']), int(body['end'])))
            if p == '/api/save_patch':
                if int(body['file']) in locks.locked_rooms():
                    return self.send({'error': LOCKED_MSG % int(body['file'])})
                fid, off = int(body['file']), int(body['off'])
                _, _, data = room_files(fid)
                code = RoomScript(data).code
                new = bytes.fromhex(body['new'].replace(' ', ''))
                orig = code[off:off + len(new)]
                if len(new) == 0:
                    return self.send({'error': 'no bytes'})
                bad = patches.walk_check(new.hex(), off)
                if bad:
                    return self.send({'error': 'build check: ' + bad})
                ed = edits_load()
                lst = ed.setdefault('hand', {}).setdefault(str(fid), [])
                lst[:] = [x for x in lst if int(x[0], 16) != off]
                lst.append(['%04X' % off, orig.hex(), new.hex(), body.get('note', '') or 'editor'])
                edits_save(ed)
                return self.send({'ok': True})
            if p == '/api/delete_patch':
                if int(body['file']) in locks.locked_rooms():
                    return self.send({'error': LOCKED_MSG % int(body['file'])})
                fid, off = str(int(body['file'])), int(body['off'])
                ed = edits_load()
                ed.get('hand', {})[fid] = [x for x in ed.get('hand', {}).get(fid, []) if int(x[0], 16) != off]
                edits_save(ed)
                return self.send({'ok': True})
            if p == '/api/toggle' and body.get('what') != 'name':
                if int(body['file']) in locks.locked_rooms():
                    return self.send({'error': LOCKED_MSG % int(body['file'])})
            if p == '/api/toggle':
                fid = str(int(body['file']))
                ed = edits_load()
                what = body['what']
                if what == 'disabled':
                    s = set(ed.setdefault('disabled', {}).get(fid, []))
                    k = '%04X' % int(body['off'])
                    s ^= {k}
                    ed['disabled'][fid] = sorted(s)
                elif what == 'untouched':
                    s = set(ed.setdefault('untouched', {}).get(fid, []))
                    s ^= {int(body['entity'])}
                    ed['untouched'][fid] = sorted(s)
                elif what == 'off_room':
                    s = set(ed.setdefault('off_rooms', []))
                    s ^= {int(fid)}
                    ed['off_rooms'] = sorted(s)
                elif what == 'name':
                    ed.setdefault('room_names', {})[fid] = body.get('name', '')
                    for r in STATE['rooms']:
                        if r['file'] == int(fid):
                            r['name'] = body.get('name', '')
                edits_save(ed)
                return self.send({'ok': True})
            if p == '/api/label':
                return self.send(save_label(body))
            if p == '/api/roompic/capture':
                return self.send(capture_room(int(body['file'])))
            if p == '/api/build':
                return self.send(build())
            if p == '/api/bridge/send':
                return self.send(bridge_send([l for l in body.get('lines', []) if l.strip()]))
            if p == '/api/settings':
                for k in ('lua_dir',):
                    if k in body:
                        STATE['cfg'][k] = body[k].strip().rstrip('\\/') or None
                if body.get('theme') in ('light', 'dark'):
                    STATE['cfg']['theme'] = body['theme']
                cfg_save()
                return self.send({'ok': True, 'cfg': STATE['cfg']})
            if p == '/api/finding':
                return self.send(finding(body))
            return self.send({'error': 'not found'}, 404)
        except Exception as e:
            return self.send({'error': '%s: %s' % (type(e).__name__, e)}, 500)


def main():
    ap = argparse.ArgumentParser(description='Chrono Cross (NA-PSX) CSR scene editor')
    ap.add_argument('--disc1', help='your Chrono Cross (USA) disc 1 .bin')
    ap.add_argument('--lua-dir', help='folder with cc_csr.lua / cc_bridge.lua (optional)')
    ap.add_argument('--port', type=int, default=8765)
    ap.add_argument('--no-browser', action='store_true')
    a = ap.parse_args()
    cfg = json.load(open(CONFIG)) if os.path.exists(CONFIG) else {}
    if a.disc1:
        cfg['disc1'] = os.path.abspath(a.disc1)
    if a.lua_dir:
        cfg['lua_dir'] = a.lua_dir.rstrip('\\/')
    if not cfg.get('disc1') or not os.path.exists(cfg['disc1']):
        picked = ask_for_disc()
        if not picked:
            sys.exit('Give your disc image once: python -m csr.editor --disc1 "path/to/Chrono Cross (Disc 1).bin"')
        cfg['disc1'] = picked
    STATE['cfg'] = cfg
    cfg_save()
    STATE['disc'] = Disc(cfg['disc1'])
    threading.Thread(target=scan_rooms, daemon=True).start()
    url = 'http://127.0.0.1:%d/' % a.port
    try:
        srv = ThreadingHTTPServer(('127.0.0.1', a.port), H)
    except OSError:                       # already running: just show it
        print('The editor is already running - opening %s' % url)
        if not a.no_browser:
            webbrowser.open(url)
        return
    print('Chrono Cross (NA-PSX) CSR editor: %s  (close this window or press Ctrl+C to stop)' % url)
    if not a.no_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    srv.serve_forever()
