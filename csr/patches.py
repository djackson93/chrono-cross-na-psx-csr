"""All patch types, applied to one decompressed room script.

Order matters and is the same everywhere (Lua tester, disc builder):
  1. hand-made overrides (hand_patches.py) - if a room has any, the generated
     cutscene skips for that room are NOT used
  2. generated cutscene skips (events.py)
  3. movie skips
  4. text-box removal (only where 1-3 didn't already change bytes)
Every patch checks the original bytes first and is skipped if they differ.
"""
from .script import RoomScript, length, u16
from .events import gen_room, KEEP, KEEP_FE, item_text
from .hand_patches import HAND, DISABLED, UNTOUCHED, OFF_ROOMS, FADE


def movie_patches(rs):
    """PLAY_MOVIE (7E) / D4 movie, plus the WAIT_MOVIE (7F) after it.

    The game leaves field mode to play a movie. DC(room, param) right before a
    movie means "after the movie, go to this room"; we turn DC+movie+7F into
    SET_NEXT_ROOM (5A) with the same arguments, so the story still moves on.
    Any other movie (+7F) becomes NOPs and the script simply continues.
    """
    code = rs.code; out = []
    for seg in rs.segments():
        for i, p in enumerate(seg):
            if code[p] not in (0x7E, 0xD4):
                continue
            n = length(code, p)
            nxt = seg[i + 1] if i + 1 < len(seg) else None
            end = nxt + 1 if nxt is not None and code[nxt] == 0x7F else p + n
            prv = seg[i - 1] if i > 0 else None
            if prv is not None and code[prv] == 0xDC and prv + 5 == p:
                start, new = prv, bytes([0x5A]) + code[prv + 1:prv + 5]
                note = 'movie %d -> SET_NEXT_ROOM' % code[p + 1]
            else:
                start, new, note = p, b'', 'movie %d removed' % code[p + 1]
            new += bytes([0x0C]) * ((end - start) - len(new))
            out.append({'off': start, 'expect': code[start:end].hex(), 'new': new.hex(), 'note': note})
    return out


def text_patches(rs, msgs=None):
    """Plain text boxes: DIALOG (E0) or CHARACTER_DIALOG (E3) immediately
    followed by WAIT_DIALOG (E2). Choice boxes have E1 in between and are kept,
    and so is the text right before/after an item or money give (events.item_text)."""
    code = rs.code; out = []
    keep = item_text(code, list(rs.segments()), msgs)
    # Prompt rule (for now): text in a touch script (an entity's script 3,
    # started by walking into something - e.g. the "jump down?" box at a
    # cliff) is kept, unless that script is a story scene. Text you get by
    # talking to someone (script 2) and text in scenes is still removed.
    # (Later option: keep all text outside scenes.)
    # A touch script counts as a scene here only if it changes the story
    # (STORY_OPS) or shows 2+ plain text boxes; a one-box prompt (cliff "jump
    # down?", map 52 entity 16) keeps its text.
    from .events import Room, STORY_OPS, item_interaction
    room = Room(rs)
    touch = {room.tabs[e][3] for e in range(room.ne) if len(room.tabs[e]) > 3 and room.tabs[e][3]}
    def prompt(seg):
        ops = [code[p] for p in seg]
        boxes = sum(1 for a, b in zip(seg, seg[1:]) if code[a] in (0xE0, 0xE3) and code[b] == 0xE2)
        # only narration (E0, no speaker) counts as a prompt; a character
        # speaking when you walk past (map 67 Fossil Valley soldier) is dialogue
        return not any(o in STORY_OPS for o in ops) and boxes <= 1 and 0xE3 not in ops
    # Item rule: a script that gives an item/money and doesn't change the story
    # (a chest, a pickup) keeps all its text - e.g. the map 55 feather chest,
    # whose "got it" messages sit in branches by item count.
    def item_script(seg):
        return item_interaction([code[p] for p in seg])
    for seg in rs.segments():
        if seg and ((seg[0] in touch and prompt(seg)) or item_script(seg)):
            continue
        for a, b in zip(seg, seg[1:]):
            if code[a] in (0xE0, 0xE3) and code[b] == 0xE2 and a + length(code, a) == b and a not in keep:
                out.append((a, b - a))           # (offset, length of E0/E3); E2 follows
    return sorted(set(out))


def walk_check(new_hex, off=None):
    """Step through a patch's new bytes the way the game will and make sure it
    ends exactly on its last instruction (a JUMP, or NOPs). Instant camera moves
    (5D/5E with literal duration 0) step 2 bytes further than their length.
    With the patch's offset known, a JUMP in the middle is fine too, as long as
    it lands on one of the patch's own instruction starts, its end, or outside
    it (hand-written bytes with their own branch, e.g. "only if slot 3 exists")."""
    from .events import camera_duration
    n = bytes.fromhex(new_hex); pos = 0
    starts, mids = set(), []
    # Walk it exactly as the game does. (The old "third-last byte is 01, so it
    # ends in a JUMP" guess misfired on endings like 3C 01 80 00.)
    while pos < len(n):
        step = length(n, pos)
        if step <= 0: return 'unknown instruction %02X at +%d' % (n[pos], pos)
        if n[pos] in (0x5D, 0x5E) and pos + 1 < len(n) and n[pos + 1] == 0x00 \
                and camera_duration(n, pos) == (True, 0):
            step += 2
        starts.add(pos)
        if n[pos] == 0x01:
            if pos + 3 == len(n):
                return None
            if off is None:
                return 'JUMP before the end (+%d)' % pos
            mids.append((pos, int.from_bytes(n[pos + 1:pos + 3], 'little') - off))
        pos += step
    if pos != len(n):
        return 'runs past the end (+%d of %d)' % (pos, len(n))
    for at, t in mids:
        if 0 <= t < len(n) and t not in starts:
            return 'JUMP at +%d lands in the middle of an instruction (+%d)' % (at, t)
    return None


def keep_ops(rs):
    """Offsets of recruitment instructions (events.KEEP / KEEP_FE) in this room."""
    code = rs.code; out = set()
    for seg in rs.segments():
        for p in seg:
            if code[p] in KEEP or (code[p] == 0xFE and code[p + 1] in KEEP_FE):
                out.add(p)
    return out


def check_keep(off, new, keeps):
    """Recruitment ops jumped over by a patch written at `off`: anything from
    `off` up to the patch's last JUMP target. A patch with no JUMP (pure NOPs)
    is checked over its own length."""
    n = bytes.fromhex(new); end = off + len(n)
    if len(n) >= 3 and n[-3] == 0x01:
        end = max(end, n[-2] | n[-1] << 8)
    return sorted(k for k in keeps if off <= k < end)


FADE_FRAMES = 10
_BLACK = bytes.fromhex('680280ff80ff80ff80') + bytes([FADE_FRAMES, 0x80])     # SET_SCREEN_RGB to black
_NORMAL = bytes.fromhex('6802800080008000 80'.replace(' ', '')) + bytes([FADE_FRAMES, 0x80])
_WAIT = bytes([0x2D, FADE_FRAMES, 0x80])


def _rgb(level, frames):
    return bytes.fromhex('680280' + (level + '80') * 3) + bytes([frames, 0x80])


def with_fade(x, mode='both'):
    """A generated skip that shows the player something was skipped.
      both: fade to black, wait, the skip's own replayed lines, fade back in, wait, JUMP
      out:  wait 15 frames (let the room's own fade-in come up), start a slow
            45-frame fade to black WITHOUT waiting, JUMP - so it fades while the
            next lines play (map 224: while Serge walks in)
      in:   the skip's lines, fade back in, wait, JUMP (ends an 'out' fade)
    Uses room the skipped code left free; returns the plain skip if it doesn't fit."""
    n = bytes.fromhex(x['new'])
    if len(n) < 3 or n[-3] != 0x01:
        return x['new']
    body, jump = n[:-3], n[-3:]
    black, normal = _rgb('ff', FADE_FRAMES), _rgb('00', FADE_FRAMES)
    if mode == 'out':
        out = bytes([0x2D, 15, 0x80]) + body + _rgb('ff', 45) + jump
    elif mode == 'in':
        out = body + normal + _WAIT + jump
    else:
        out = black + _WAIT + body + normal + _WAIT + jump
    if x['off'] + len(out) > x['K']:
        return x['new']
    return out.hex()


def jump_first(off, new_hex):
    """NOPs then a JUMP to the patch's own end -> the JUMP first, NOPs after.
    The game runs only a few instructions per frame, so 800 NOPs before the
    jump cost about 2 seconds (map 214's skip, map 220's). Only done when the
    jump goes to the patch's end, where running through the NOPs lands anyway,
    so anything that jumps into the middle still ends up in the same place."""
    n = bytes.fromhex(new_hex)
    if len(n) < 7 or n[-3] != 0x01 or u16(n, len(n) - 2) != off + len(n):
        return new_hex
    k = len(n) - 3
    while k > 0 and n[k - 1] == 0x0C:
        k -= 1
    # k must be an instruction start (the NOP run begins after whole instructions)
    pos = 0
    while pos < k:
        step = length(n, pos)
        if not step or step <= 0:
            return new_hex
        pos += step
    if pos != k or len(n) - 3 - k < 4:
        return new_hex
    return (n[:k] + n[-3:] + b'\x0c' * (len(n) - 3 - k)).hex()


def rest_at_original_end(expect_hex, new_hex):
    """A shortened script that ends early (body, STOP/RETURN, then 00 padding)
    is rewritten as body + NOPs + the end instruction at the ORIGINAL end
    position. A character whose script has finished rests on its end
    instruction; the party screen (FE5B) reloads the room script from disc
    and resumes every character where it rests, so that spot must be an end
    instruction in the original too (Termina: Kid's shortened walk left her
    resting mid-instruction -> reset to the title screen)."""
    old = bytes.fromhex(expect_hex); new = bytes.fromhex(new_hex)
    if len(old) != len(new) or not old or old[-1] not in (0x00, 0x0D):
        return new_hex
    pos = 0
    while pos < len(new):
        op = new[pos]
        if op in (0x00, 0x0D):
            rest = new[pos + 1:]
            if rest and all(b == 0 for b in rest) and op == old[-1]:
                return (new[:pos] + b'\x0c' * len(rest) + bytes([op])).hex()
            return new_hex
        step = length(new, pos)
        if step <= 0: return new_hex
        pos += step
    return new_hex


def room_patches(fid, data, msgs=None):
    """Everything for one room. Returns dict with 'events' (list of
    {off, expect, new, note}), 'text' (list of (off, len)), 'stats'."""
    rs = RoomScript(data)
    if not rs.valid():
        return None
    if fid in OFF_ROOMS:
        return {'events': [], 'text': [], 'generated': []}
    disabled = DISABLED.get(fid, set())
    # Hand patches (csr/hand_patches.py) win: a generated skip is dropped if
    # the code it skips overlaps the code a hand patch skips or overwrites.
    hand = [{'off': o, 'expect': e, 'new': jump_first(o, rest_at_original_end(e, n)), 'note': note}
            for o, e, n, note in HAND.get(fid, [])]
    def span(off, new_hex):
        n = bytes.fromhex(new_hex); end = off + len(n)
        if len(n) >= 3 and n[-3] == 0x01:
            end = max(end, n[-2] | n[-1] << 8)
        return off, end
    hspans = [span(h['off'], h['new']) for h in hand]
    _, gen, _ = gen_room(rs, msgs=msgs)
    gen = [x for x in gen if x['off'] not in disabled
           and not any(x['off'] < b and a < max(x['K'], x['off'] + len(bytes.fromhex(x['new'])))
                       for a, b in hspans)]
    for x in gen:
        if x['off'] in FADE.get(fid, {}):
            x['new'] = with_fade(x, FADE[fid][x['off']])
            x['expect'] = rs.code[x['off']:x['off'] + len(bytes.fromhex(x['new']))].hex()
    events = hand + [{'off': x['off'], 'expect': x['expect'], 'new': x['new'],
                      'note': 'cutscene %04X->%04X (%d frames)%s' % (x['off'], x['K'], x['frames'],
                                                                     ', fade ' + FADE[fid][x['off']] if x['off'] in FADE.get(fid, {}) else '')}
                     for x in gen]
    events += [m for m in movie_patches(rs) if m['off'] not in disabled]
    keep_ents = UNTOUCHED.get(fid)
    if keep_ents:
        from .events import Room
        room = Room(rs)
        events = [e for e in events if room.entity_at(e['off']) not in keep_ents]
    for e in events:
        bad = walk_check(e['new'], e['off'])
        if bad:
            raise SystemExit('room file %d: patch at %04X: %s' % (fid, e['off'], bad))
    keeps = keep_ops(rs)
    for e in events:
        hit = check_keep(e['off'], e['new'], keeps)
        if hit:
            raise SystemExit('room file %d: patch at %04X would skip a rename/party screen at %s '
                             '(recruitment rule, see csr/events.py KEEP)'
                             % (fid, e['off'], ', '.join('%04X' % k for k in hit)))
    spans = [(e['off'], e['off'] + len(bytes.fromhex(e['new']))) for e in events]
    text = [(p, l) for p, l in text_patches(rs, msgs)
            if p not in disabled and not any(a < p + l + 1 and p < b for a, b in spans)]
    if keep_ents:
        text = [(p, l) for p, l in text if room.entity_at(p) not in keep_ents]
    # Input boxes: a message starting with control code 10 + the digit list
    # 0-9 asks for a number (map 192
    # dial: "0 times to the right"); the answer lands in var[0018] and the
    # script reads it. These are kept like choice boxes.
    if msgs:
        from . import msgtext
        _, M = msgtext.messages(msgs)
        def asks_number(p):
            c = rs.code
            m = u16(c, p + (1 if c[p] == 0xE0 else 2))
            return m < len(M) and bytes.fromhex('28292a2b2c2d2e2f3031') in M[m] and 0x10 in M[m][:4]
        # Value boxes: a message with code 0B prints a number from the game
        # (map 168 wall: "This week's code: ..."). They carry information
        # the player needs, so they are kept too.
        def shows_value(p):
            c = rs.code
            m = u16(c, p + (1 if c[p] == 0xE0 else 2))
            return m < len(M) and any(x == 0x0B for _, x in msgtext.tokens(M[m]))
        text = [(p, l) for p, l in text if not asks_number(p) and not shows_value(p)]
    events += text_sync_loops(rs, text, events)
    return {'events': events, 'text': text, 'generated': gen}


def text_sync_loops(rs, text, events):
    """Loops that wait for a text box the CSR removed, NOPed.

    Scenes keep characters in step with their lines by waiting on var[0022],
    which the game moves as a text box opens and turns pages:
        RUN helper script (async)        -> CHARACTER_DIALOG(...)
        IF var[0022] == 0 -> loop        (wait for the box to open)
        IF var[0022] < 2  -> loop        (wait for page 2)
    With the box removed the value never moves and the scene freezes (map 220
    Korcha/Macha, map 227 Kid). A loop is removed only when the last text box
    its script started - its own DIALOG, or the dialogue in a script it just
    RAN - is one the CSR removed; kept boxes (choices, items) keep their loops."""
    c = rs.code
    removed = {p for p, _ in text}
    ins = {}
    for seg in rs.segments():
        for q in seg:
            ins[q] = length(c, q)
    starts = {x for t in rs.tabs for x in t if x}
    starts |= {u16(c, q + 1) for q in ins if c[q] == 0x05}           # CALL targets
    tab = rs.tabs

    def dialog_state(q):
        """'removed' / 'kept' for the text boxes of the script starting at q, None if it has none."""
        seen = []
        while q in ins and len(seen) < 400:
            o = c[q]
            if o in (0xE0, 0xE3):
                seen.append(q in removed)
            if o in (0x00, 0x0D, 0x3B):
                break
            q += ins[q]
        seen = [x for x in seen if x is not None]
        if not seen:
            return None
        return 'removed' if all(seen) else 'kept'

    def target(q):
        ent, slot = c[q + 1], c[q + 2] & 0x1F
        if ent == 0xFB or ent >= 0x80:
            return None
        if ent < len(tab) and slot < len(tab[ent]) and tab[ent][slot]:
            return tab[ent][slot]
        return None

    # var[0022] is also an ordinary flag between characters (map 62: entity 4
    # sets it, entity 3 waits for it). If any OTHER entity sets it to something
    # non-zero, a loop may be waiting for that entity, not for the text: keep it.
    from .events import Room
    room = Room(rs)
    setters = set()
    for q in ins:
        o = c[q]
        if c[q + 1:q + 3] != b'\x22\x00':
            continue
        if o in (0x11, 0x17) or (o == 0x10 and u16(c, q + 3) != 0):
            setters.add(room.entity_at(q))
    busy = [(e['off'], e['off'] + len(bytes.fromhex(e['new']))) for e in events]
    out, last = [], None
    for q in sorted(ins):
        if q in starts:
            last = None
        o = c[q]
        if o in (0xE0, 0xE3):
            last = 'removed' if q in removed else 'kept'
        elif o in (0x07, 0x08, 0x09):
            t = target(q)
            st = dialog_state(t) if t is not None else None
            if st:
                last = st
        elif o == 0x02 and u16(c, q + 1) == 0x0022 and ins.get(q) == 8:
            j = q + 8
            if c[j:j + 1] == b'\x01' and u16(c, j + 1) == q and u16(c, q + 6) == j + 3 \
                    and last == 'removed' and not any(a < j + 3 and q < b for a, b in busy) \
                    and not (setters - {room.entity_at(q)}):
                out.append({'off': q, 'expect': c[q:j + 3].hex(), 'new': '0c' * 11,
                            'note': 'wait for a removed text box (var[0022] loop)'})
    return out


def apply(data, rp):
    """Apply room_patches() output to the script bytes; returns (new bytes, counts)."""
    rs = RoomScript(data)
    d = bytearray(data); base = rs.base; counts = {'events': 0, 'text': 0, 'mismatch': 0}
    for e in rp['events']:
        old, new = bytes.fromhex(e['expect']), bytes.fromhex(e['new'])
        if bytes(d[base + e['off']:base + e['off'] + len(old)]) != old:
            counts['mismatch'] += 1; continue
        d[base + e['off']:base + e['off'] + len(new)] = new; counts['events'] += 1
    for p, l in rp['text']:
        if d[base + p] in (0xE0, 0xE3) and d[base + p + l] == 0xE2:
            d[base + p:base + p + l + 1] = b'\x0c' * (l + 1); counts['text'] += 1
    return bytes(d), counts


def fingerprint(data):
    """Identifies a room script in RAM: hash over entity count + pointer tables +
    first 256 bytecode bytes, h = (h*257 + b) mod 4294967291 (same in Lua)."""
    rs = RoomScript(data); h = 0
    for b in data[0x80:min(len(data), rs.base + 0x100)]:
        h = (h * 257 + b) % 4294967291
    return h


# --- Trigger walk-ins (speedrun rule) ------------------------------------
# When the party walks into a trigger, slot 1 runs to the spot and slots 2
# and 3 WALK into their starting places; runners save time by bringing
# slots 2/3 close before touching the trigger. Scenes started that way keep
# those walk-ins (see docs/PATCHING-GUIDE.md). The generator never skips a
# character's walk; this check reports patches (hand-made ones, in practice)
# that drop such a walk.
WALK_OPS = (0x42, 0x3F, 0x46)


def trigger_walk_report(fid, data, events):
    """Report patches that drop the walk-in of party slot 2/3 at the START of a
    scene begun by walking into a trigger (an entity's script 3): the part of
    that script before its first text box, choice or battle."""
    from .events import Room
    from .script import length
    rs = RoomScript(data)
    if not rs.valid():
        return []
    room = Room(rs); c = rs.code
    # party entities in order = slots 1, 2, 3; RUN targets FF / FE / FD are slots 1 / 2 / 3
    pcs = sorted(room.pc_entities)[:3]
    slot = {e: i + 1 for i, e in enumerate(pcs) if i >= 1}     # slots 2 and 3 only
    if not slot:
        return []

    def ops(code, a, end):
        while a < end:
            n = length(code, a) or 1
            yield a, code[a]
            a += n

    def walks(a):
        for _ in range(60):
            if a >= len(c):
                return False
            if c[a] in WALK_OPS:
                return True
            if c[a] in (0x00, 0x3B):
                return False
            a += length(c, a) or 1
        return False

    def run_target(q):
        if c[q] not in (7, 8, 9):
            return None
        t, s = c[q + 1], c[q + 2] & 0x1F
        if t in (0xFE, 0xFD):
            e = next((x for x, k in slot.items() if k == (2 if t == 0xFE else 3)), None)
        else:
            e = t if t in slot else None
        return (e, s) if e is not None else None

    # Where a scene begun by a trigger starts: a DISABLE_CONTROLS (2C) whose
    # nearest script start (by address) is some entity's script 3 (touch).
    # Its walk-ins are the RUNs of slot 2/3 walk scripts after it and before
    # the first text, choice or battle.
    starts = sorted((p, k) for t in rs.tabs for k, p in enumerate(t)
                    if p and p < len(c) and c[p] not in (0x00, 0x0D))   # empty scripts don't count
    def slot_at(q):
        best = None
        for p, k in starts:
            if p > q:
                break
            best = k
        return best
    start_runs = {}                     # RUN offset -> (entity, script)
    for q0 in sorted(room.ins):
        if c[q0] != 0x2C or slot_at(q0) != 3:
            continue
        a = q0
        for _ in range(200):
            if a >= len(c) or c[a] in (0xE0, 0xE1, 0xE3, 0xE4, 0xC9, 0x00, 0x3B):
                break
            rt = run_target(a)
            if rt and rs.tabs[rt[0]][rt[1]] and walks(rs.tabs[rt[0]][rt[1]]):
                start_runs[a] = rt
            elif c[a] in (0x84, 0x85):          # PARTY_SPLIT / wait for it
                start_runs[a] = None
            a += length(c, a) or 1
    if not start_runs:
        return []
    walk_scripts = {rt: q for q, rt in start_runs.items() if rt}
    out = []
    for ev in events:
        off = ev['off']; old = bytes.fromhex(ev['expect']); new = bytes.fromhex(ev['new'])
        end = off + len(old)
        # (a) one of those walk scripts loses its walk
        e = room.entity_at(off)
        if e in slot:
            t = rs.tabs[e]
            s = max((i for i, a in enumerate(t) if a and a <= off), key=lambda i: t[i], default=None)
            if (e, s) in walk_scripts:
                had = any(op in WALK_OPS for _, op in ops(c, off, end))
                keeps = any(op in WALK_OPS for _, op in ops(new, 0, len(new)))
                if had and not keeps:
                    out.append('%04X: party slot %d walk-in (script %d, run by the trigger at %04X) is no longer a walk'
                               % (off, slot[e], s, walk_scripts[(e, s)]))
                continue
        # (b) a patch over the trigger's start skips the RUN of a walk-in
        jend = end
        if len(new) >= 3 and new[0] == 0x01:
            jend = max(end, new[1] | new[2] << 8)
        for q, rt in start_runs.items():
            n = length(c, q) or 1
            if off <= q < jend and c[q:q + n] not in new:
                if rt:
                    out.append('%04X: trigger scene skips the party slot %d walk-in (RUN at %04X, script %d)'
                               % (off, slot[rt[0]], q, rt[1]))
                else:
                    out.append('%04X: trigger scene skips the party split at %04X (%s)'
                               % (off, q, 'PARTY_SPLIT' if c[q] == 0x84 else 'wait for the split'))
    return out
