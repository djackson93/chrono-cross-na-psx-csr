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
from .hand_patches import HAND, DISABLED, UNTOUCHED, OFF_ROOMS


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
    hand = [{'off': o, 'expect': e, 'new': rest_at_original_end(e, n), 'note': note} for o, e, n, note in HAND.get(fid, [])]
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
    events = hand + [{'off': x['off'], 'expect': x['expect'], 'new': x['new'],
                      'note': 'cutscene %04X->%04X (%d frames)' % (x['off'], x['K'], x['frames'])}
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
    return {'events': events, 'text': text, 'generated': gen}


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
