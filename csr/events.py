"""Cutscene skips ("event skips") for Chrono Cross room scripts.

See docs/HOW-PATCHES-WORK.md for the full explanation.
"""
# Cutscene-skip generator.
#
# For every "event" script segment (one that sets SCENARIO_FLAG or adds a
# character to the party/roster) it finds presentation runs: stretches after
# DISABLE_CHARACTER_CONTROLS made only of skippable instructions. Each run is
# replaced by a small trampoline written over its first bytes:
#   [replayed persistent state: last song / fade / layers / visibility] + JUMP K
# where K is the next instruction that changes game state (or a choice box).
#
# Safety checks per run:
#   * every CALL target and every actor script started (RUN_ENTITY_SCRIPT_*)
#     is followed recursively and must also be presentation-only
#   * every branch inside the run must land inside the run (or on K)
#   * no branch anywhere in the file may land inside the trampoline bytes
#   * the trampoline must fit in the run
import collections
from .script import length, u16, RoomScript

# ---- opcode classes -------------------------------------------------------
SAFE = {0x0C, 0x2D, 0x2E, 0x2F, 0x30, 0x31, 0x32, 0x33, 0x3A, 0x3C, 0x62,
        0x8E, 0x9E, 0x9F, 0xA9, 0xC0, 0xC4, 0xC6,
        0xCB, 0xCC, 0xE0, 0xE2, 0xE3, # 34: actor display flag, B7: actor +0x10E (from handlers in RAM)
        # actor-local / scratchpad writes only
        # adds a room animation-table entry (800AB3B0)
        0xC2, 0x59, 0xCA, 0x28, 0xA1, 0x2A,   # lighting/colour, yield, actor fields
        0x9B, 0x9C, 0xD3}         # sound calls only
SAFE_FE = {0x1D, 0x41, 0x07, 0x2D, 0x0E, 0x5A, 0x19,
           # tweens a room animation-table entry (800AB328)
           0x47}   # actor fields only
# Recruitment rule: a skip may run UP TO a recruitment and start again AFTER
# it, but never through it. These instructions are never skipped, so the
# player still gets every rename screen and party screen, the same as in the
# normal game (menu time stays the same as a real run).
#   7B ADD_CHARACTER_TO_PARTY   96 ADD_CHARACTER_TO_ROSTER
#   FE4A RENAME_CHARACTER       FE84 SETUP_RENAME_SCREEN
#   FE5B SETUP_PARTY_SCREEN
# None of them are in SAFE/SAFE_FE, so the generator always stops on them;
# patches.check_keep() also rejects any patch (hand-made ones included) that
# jumps over one.
KEEP = {0x7B, 0x96}
KEEP_FE = {0x4A, 0x84, 0x5B}
# 84 (party split: sets the split bits in 0x800E411C and the leader's
# position; 85 waits for it) and 86 (party regroup: followers walk back into the leader; 86 00 starts it,
# 86 01 waits for it) is deliberately NOT safe: skipping it leaves the party
# split and the player can't move (softlock found on the map 25 pillar);
# skipping 84 left 85 waiting on a split that never happened (map 23
# teleporter softlock). Neither is in SAFE, so skips always stop on them.
# Sound effects inside a skipped stretch are played by the trampoline when
# they fit, so switches and pads still give their sound (SOUNDS).
SOUNDS = {0xC6, 0x9C}
# Not replayed: D3/9B look up a named sound resource and start it; firing
# several at once and then leaving the room hung the sound driver
# (map 26 heartbeat skip -> black screen in map 31, stuck in a sound-RAM
# transfer wait inside FE3F). Skipping them is fine; replaying them is not.
EXIT_OPS = {0x7E, 0xD4, 0x5A, 0xDC}     # movie / next room: nothing to hear after

def leads_to_exit(room, seg, j):
    # the stretch ends right before a movie or a room change, with only
    # setup (NOPs, var writes, screen colour, party/roster changes) in between
    for q in seg[j:j + 16]:
        c = room.code[q]
        if c in EXIT_OPS: return True
        if c in (0x0C, 0x68, 0x6C, 0x7D, 0x97, 0x99, 0x7F) or 0x10 <= c <= 0x21 or c in FLOW: continue
        return False
    return False

# Item rule: the text box right before or right after a RECEIVE_ITEM (BB) or
# RECEIVE_MONEY (BD) is kept ("Got 200 G" etc.), and skips stop on it.
# Only sounds, waits and dialog-window setup may sit between them.
GIVES = {0xBB, 0xBD}
GIVE_GAP = {0x62, 0x9E, 0x9F, 0x3A, 0x2D} | SOUNDS

# Item notice rule: a box whose message starts with control code 1C (item
# name) or 1B is the game's "received X" notice. Some items are given by a
# story bit, not BB/BD (Lizard Rock, map 50/52/54: the Komodo scale box after
# the pup fight), so these boxes are kept and skips stop on them too.
NOTICE_CODES = (0x1B, 0x1C)

def notice_text(code, segs, msgs):
    if not msgs:
        return set()
    from . import msgtext
    _, M = msgtext.messages(msgs)
    keep = set()
    for seg in segs:
        for p in seg:
            # DIALOG (E0 msg) or CHARACTER_DIALOG (E3 speaker msg): map 214 shows
            # Kid's item box through E3 attached to Kid
            if code[p] in (0xE0, 0xE3):
                q = p + 1 if code[p] == 0xE0 else p + 2
                m = code[q] | code[q + 1] << 8
                if m < len(M) and M[m][:1] and M[m][0] in NOTICE_CODES:
                    # through a character (E3) only a real item box counts: it has the
                    # item-name slot (0E); "{Zoah}: ONLY I CAN OPEN THAT." starts with
                    # the same code but is a line of dialogue
                    if code[p] == 0xE0 or 0x0E in M[m]:
                        keep.add(p)
    return keep

def item_text(code, segs, msgs=None):
    keep = notice_text(code, segs, msgs)
    for seg in segs:
        for i, p in enumerate(seg):
            if code[p] not in GIVES: continue
            k = i - 1
            while k >= 0 and code[seg[k]] in GIVE_GAP: k -= 1
            # narration only ("Received X!"), not a character's line next to the
            # give (map 78: Kid's "I'll go along with ya" was kept)
            if k >= 1 and code[seg[k]] == 0xE2 and code[seg[k - 1]] == 0xE0:
                keep.add(seg[k - 1])
            k = i + 1
            while k < len(seg) and (code[seg[k]] in GIVE_GAP or code[seg[k]] in GIVES): k += 1
            if k < len(seg) and code[seg[k]] == 0xE0:
                keep.add(seg[k])
    return keep

# Party rule: inside a party member's own scripts (Serge, Kid, ...) only these
# count as safe. Anything else there changes a setting on the character that
# lasts into gameplay - e.g. A5 sets +0x24E, "turn to face where you walk";
# the pier scene (map 37) turns it off, then back on in a RUN'd script that a
# skip jumped over, and Serge stayed facing Leena while walking.
PARTY_OK = {0x0C, 0x2D, 0x2E, 0x2F, 0x30, 0x31, 0x32, 0x33, 0x3A, 0x3C, 0xC4, 0xCB,
            0x62, 0xE0, 0xE2, 0xE3, 0xC6, 0x9C, 0x88, 0x36}

# FE22 CHANGE_FX_VOLUME: sound volume only, but it lasts, so it is replayed.
# FE1D = music volume fade (frames, volume): lasting, so the last one in a
# skipped stretch is replayed (map 78: Termina's music fade-in was skipped
# and the town stayed silent). 8A waits for a song to load and is no longer
# skipped, so a replayed fade never lands on a song still loading.
REPLAY_FE = {0x22, 0x1D}
# 35 changes an actor's flags for good, so it is replayed, not dropped.
# Opcodes that write lasting game state outside the actor (found by scanning
# their handlers for stores to the control word 0x800E411C, the party arrays
# 0x800724F0/0x8007E6C0 and field state 0x800E54xx-0x800E57xx):
#   B2 save/restore party lineup (OVERRIDE_FOLLOW). Skipping B2 00 left the
#      lineup swapped -> black-screen hang loading map 31 after the dream.
#   BE, C5, FE43, FE6B: not understood yet -> never skipped.
#   5D/5E camera: replayed (last camera command), not dropped.
# C0 xx releases/resets a character's animation; after a C1 load it frees the
# loaded animation. A skip that jumped over it left Glenn's animation loaded
# (Termina) and the party screen (FE5B) later reset the game to the title.
# So the last C0 per character in a skipped stretch is replayed.
# The original always switches the pose back first (3C SET_ANIMATION, often a
# short 2D wait, then C0). Releasing while the special pose is still the active
# one never finishes: Leena froze on the Arni pier (map 37, after the choice)
# on the patched disc. So a replayed C0 brings the 3C (+ wait) right before it.
REPLAY = {0x88, 0x36, 0x80, 0x81, 0xA8, 0x75, 0x35, 0x5D, 0x5E, 0xC0}

# Character rule (Lizard Rock push in map 50: the rock's walks and final
# SET_POSITION were skipped, its collision change was not -> you could walk
# through a rock that never moved):
#   MOVES: walking is never skipped, anywhere (needs floor heights to fake).
#   ACTOR_SET: settings that last on the character running the script
#     (position, speed, walk animation, facing mode, loaded animations,
#     display/flag ops). In the character's own script the skip re-runs the
#     last of each; inside a script called with RUN/CALL they stop the skip.
MOVES = {0x3F, 0x40, 0x42, 0x43, 0x46, 0x44, 0x5B, 0x5C}
# 44, 5B, 5C were on the safe list until a handler scan showed they write the
# character's position (+0x3C/+0x40/+0x44) or walk target (+0x1B8..+0x1BC).
# Exception (teleports, tested in Arni: 29 of 29 moves landed on the floor):
#   42 00 X Z flags speed   walk on the floor to X/Z  -> 25 X Z C0 floorpart
#       (25 = SET_POSITION_UNSIGNED: the engine puts the character on the floor)
#   3F 00 X Z Y flags       straight move to X/Z/Y    -> 26 X Z Y E0
#       (3F pins the height like 26 does)
# only with literal coordinates, in the character's own script, and in rooms
# whose own 25s all use floor part 0 (00 80). The last position change in a
# skipped stretch is replayed; "wait for the walk" (42 01 / 3F 01) is only
# skipped when its walk is in the same stretch.
ACTOR_SET = {0x25, 0x26, 0x41, 0x3D, 0xA5, 0x47, 0x8E, 0x93, 0xB7, 0x34, 0xD6, 0xC1, 0xBF}    # persistent state
FLOW = {0x01, 0x02, 0x69, 0x6A, 0x6B, 0x73, 0x94, 0x95, 0xB4, 0xE5, 0xE6}
CALLS = {0x05}
RUNS = {0x07, 0x08, 0x09}
ENDS = {0x00, 0x0D, 0x3B, 0x0B}                  # STOP / RETURN / STOP_SCRIPT / UPDATE&STOP

def jump_target(code, p):
    op = code[p]
    if op == 0x01: return u16(code, p + 1)
    if op == 0x02: return u16(code, p + 6)
    if op in (0x69, 0x6A, 0x6B, 0x94, 0x95, 0xB4, 0xE5, 0xE6): return u16(code, p + 3)
    if op == 0x73: return u16(code, p + 4)
    return None

class Room:
    def __init__(self, script, msgs=None):
        rs = script if isinstance(script, RoomScript) else RoomScript(script)
        self.ne, self.base, self.code, self.tabs = rs.ne, rs.base, rs.code, rs.tabs
        ptrs = sorted(set(p for t in self.tabs for p in t if p))
        self.ptrs = [p for p in ptrs if p < len(self.code)] + [len(self.code)]
        # decode every segment, remember instruction boundaries + all branch targets
        self.ins = {}            # pos -> size
        self.targets = collections.defaultdict(set)   # target -> {sources}
        self.segs = []
        for a, b in zip(self.ptrs, self.ptrs[1:]):
            p = a; seg = []
            while p < b:
                n = length(self.code, p)
                if n is None: break
                self.ins[p] = n; seg.append(p)
                t = jump_target(self.code, p)
                if t is not None: self.targets[t].add(p)
                if self.code[p] in CALLS: self.targets[u16(self.code, p + 1)].add(p)
                p += n
            self.segs.append(seg)
        # party-member entities: their INIT runs SETUP_PC (0E); older rule as fallback
        pcs = [e for e in range(self.ne) if self.tabs[e][0] in self.ins and self.code[self.tabs[e][0]] == 0x0E]
        self.pc_entities = pcs or [e for e in range(self.ne) if sum(1 for x in self.tabs[e] if x) >= 8][:3]
        # which entity owns each code byte (by script pointer ranges)
        starts = sorted((p, e) for e, t in enumerate(self.tabs) for p in t if p)
        self.owner_ranges = []
        for k, (p, e) in enumerate(starts):
            q = starts[k + 1][0] if k + 1 < len(starts) else len(self.code)
            self.owner_ranges.append((p, q, e))
        self._localcache = {}
        self.keep_text = item_text(self.code, self.segs, msgs)
        # a kept box keeps its WAIT_DIALOG and the window reset after it (62 ...):
        # a skip starting there showed the box without waiting and left the dialog
        # window moved for every later box (map 214, Kid's item)
        for p in list(self.keep_text):
            q = p + self.ins.get(p, 0)
            if self.code[q:q + 1] == b'\xe2':
                self.keep_text.add(q)
                q += 1
                if self.code[q:q + 1] == b'\x62' and q in self.ins:
                    self.keep_text.add(q)
        self._party_cache = {}
        self.no_compact = set()     # called scripts that must not be shortened
        self.compact_runs = set()   # RUN instructions accepted because their script can be shortened
        # Mechanism rule (Dakota: "the pillar turning off, the stairs coming
        # down, the code statue turning don't need changing - we skip character
        # animations and text"): object entities (never talk, no face, no
        # character animation) keep their scripts, and object animations in
        # any script (axis rotation, background frames stepped with waits)
        # play as in the original.
        self.object_entities = set(self._objects())
        self.mech = self._mech_ranges()
        floors = {bytes(self.code[q + 6:q + 8]) for q in self.ins if self.code[q] == 0x25}
        self.floor_part = b'\x00\x80' if floors <= {b'\x00\x80'} else None

    def _objects(self):
        speakers = {self.code[q + 1] for q in self.ins if self.code[q] == 0xE3}
        CHAR_OPS = {0x9E, 0xE0, 0xE3, 0x3C, 0xA9, 0xC1, 0xBF}
        out = []
        for e in range(self.ne):
            if e in self.pc_entities or e in speakers: continue
            mine = [q for q in self.ins if self.entity_at_fast(q) == e]
            if not mine: continue
            if any(self.code[q] in CHAR_OPS for q in mine): continue
            if any(self.code[q] == 0x3D and self.code[q + 2] != 0x00 for q in mine): continue
            static = any(self.code[q] == 0x3D and self.code[q + 2] == 0x00 for q in mine)
            moves_bg = any(self.code[q] in (0xAA, 0x80, 0x81, 0x75) for q in mine)
            if static or moves_bg: out.append(e)
        return out

    def non_characters(self):
        """Entities that never act like a character: not a party member, never
        speaks (E3) or gets an animation played on it (A9), and its own scripts
        have no dialogue, face, animation load or character pose (3C other than
        0), and has a model (SETUP_NPC). Doors, lifts, cages, effects. Object rule (Dakota: the
        pillar, stairs, statue - and the dream elevator doors - stay original):
        their scripts are never shortened."""
        if not hasattr(self, '_nonchar'):
            c = self.code
            speakers = {c[q + 1] for q in self.ins if c[q] == 0xE3}
            targets = {c[q + 1] for q in self.ins if c[q] == 0xA9}
            out = set()
            for e in range(self.ne):
                if e in self.pc_entities or e in speakers or e in targets: continue
                mine = [q for q in self.ins if self.entity_at_fast(q) == e]
                if not mine: continue
                if any(c[q] in (0x9E, 0xE0, 0xE3, 0xA9, 0xC1, 0xBF) for q in mine): continue
                if any(c[q] == 0x3C and c[q + 1] != 0 for q in mine): continue
                # something you can see: it sets up a model (0F SETUP_NPC). A
                # camera controller has none (Cape Howl entity 13, a pan) and
                # stays a normal scene script.
                if not any(c[q] == 0x0F for q in mine): continue
                out.add(e)
            self._nonchar = out
        return self._nonchar

    def entity_at_fast(self, p):
        if not hasattr(self, '_own'):
            self._own = {}
            for a, b, ee in self.owner_ranges:
                for x in range(a, b): self._own[x] = ee
        return self._own.get(p)

    def _mech_ranges(self):
        """Instruction positions that belong to an object animation: from the
        first instruction after the last dialogue wait (E2) before the first
        animation op, to the last animation op plus the waits right after it."""
        out = set()
        for seg in self.segs:
            ops = [self.code[q] for q in seg]
            mech = [k for k, q in enumerate(seg) if ops[k] == 0xAA]
            bg = [k for k, q in enumerate(seg) if ops[k] in (0x80, 0x81)]
            stepped = any(0x2D in ops[a + 1:b] and all(o in (0x2D, 0xC6, 0x0C) for o in ops[a + 1:b])
                          for a, b in zip(bg, bg[1:]))
            if stepped: mech += bg
            if not mech: continue
            first, last = min(mech), max(mech)
            a = first
            while a > 0 and ops[a - 1] != 0xE2: a -= 1
            b = last + 1
            while b < len(seg) and ops[b] in (0x2D, 0x0C): b += 1
            out.update(seg[a:b])
        return out

    def walk_teleport(self, p):
        """Bytes that put the character where this walk ends, or None."""
        c, sub = self.code[p], self.code[p + 1]
        if sub != 0x00: return None
        if c == 0x42 and self.code[p + 6] & 0xC0 == 0xC0 and self.floor_part:
            return b'\x25' + bytes(self.code[p + 2:p + 6]) + b'\xC0' + self.floor_part
        if c == 0x3F and self.code[p + 8] & 0xE0 == 0xE0:
            return b'\x26' + bytes(self.code[p + 2:p + 8]) + b'\xE0'
        return None

    def is_replay(self, p):
        c = self.code[p]
        if c in (0x42, 0x3F):
            return self.walk_teleport(p) is not None
        if c in ACTOR_SET:
            if c in (0x25, 0x26): return self.code[p + 7] & 0xE0 == 0xE0
            return True
        return c in REPLAY or (c == 0xFE and self.code[p + 1] in REPLAY_FE)

    def entity_at(self, p):
        e = None
        for a, b, ee in self.owner_ranges:
            if a <= p: e = ee
        return e

    def var_local_to(self, v, entity):
        # room variable (>= 0x400) whose bytes appear in no other entity's code
        if v < 0x400: return False
        key = (v, entity)
        if key in self._localcache: return self._localcache[key]
        pat = bytes([v & 0xFF, v >> 8]); ok = True
        for a, b, e in self.owner_ranges:
            if e != entity and pat in self.code[a:b + 1]: ok = False; break
        self._localcache[key] = ok
        return ok

    def op(self, p):
        c = self.code[p]
        return (0xFE00 | self.code[p + 1]) if c == 0xFE else c

    def in_party_script(self, p):
        if p not in self._party_cache:
            self._party_cache[p] = self.entity_at(p) in self.pc_entities
        return self._party_cache[p]

    def is_safe(self, p):
        if p in self.keep_text: return False
        if p in self.mech: return False
        o = self.op(p)
        if self.in_party_script(p) and o not in PARTY_OK:
            return False
        if o == 0x5E and self.code[p + 1] == 0x01:
            return False    # 5E 01 hands the camera back to the player: never skipped
        if o in (0x5D, 0x5E) and self.code[p + 1] == 0x00:
            if not camera_duration(self.code, p)[0]:
                return False    # duration in a variable: can't tell if it's instant
            if o == 0x5D and self.code[p + 8] & 0xC0 != 0xC0:
                return False    # position from variables the skipped code may compute
        if o >= 0xFE00: return (o & 0xFF) in SAFE_FE or (o & 0xFF) in REPLAY_FE
        if o in ACTOR_SET: return self.is_replay(p)    # replayed at the end of the skip
        if o in (0x42, 0x3F):
            if self.code[p + 1] == 0x01: return True      # wait: checked against its walk later
            return self.walk_teleport(p) is not None
        return o in SAFE or o in REPLAY

    # Follow code from `start` (CALL target or actor script) and require it to be
    # presentation-only. Returns (ok, wait_frames, replay_ops, reason)
    def pres_only(self, start, depth=0, seen=None):
        seen = seen if seen is not None else set()
        if depth > 6: return False, 0, [], 'too deep'
        work = [start]; frames = 0; rep = []
        while work:
            p = work.pop()
            steps = 0
            while True:
                if p in seen: break
                seen.add(p)
                if p not in self.ins:
                    n = length(self.code, p) if p < len(self.code) else None
                    if n is None: return False, 0, [], 'undecodable @%04X' % p
                    self.ins[p] = n
                sz = self.ins[p]; o = self.op(p); c = self.code[p]
                steps += 1
                if steps > 2000: return False, 0, [], 'runaway'
                if c in ENDS: break
                if c in ACTOR_SET or c in MOVES:
                    return False, 0, [], 'character op %02X in called script @%04X' % (c, p)
                if c == 0x2D and self.code[p + 2] & 0x80: frames += (u16(self.code, p + 1) & 0x7FFF)
                if self.is_replay(p): rep.append(p)
                if c == 0xE1: return False, 0, [], 'choice inside @%04X' % p
                if self.is_safe(p): p += sz; continue
                if c in FLOW:
                    t = jump_target(self.code, p)
                    work.append(t)
                    if c == 0x01: break
                    p += sz; continue
                if 0x10 <= c <= 0x21 and depth > 0 and self.var_local_to(u16(self.code, p + 1), self.entity_at(p)):
                    p += sz; continue
                if c in CALLS:
                    ok, f, rp, why = self.pres_only(u16(self.code, p + 1), depth + 1, seen)
                    if not ok: return False, 0, [], 'CALL %04X: %s' % (u16(self.code, p + 1), why)
                    frames += f; rep += rp; p += sz; continue
                if c in RUNS:
                    ok, f, rp, why = self.check_run(p, depth + 1)
                    if not ok: return False, 0, [], why
                    if c == 0x09: frames += f
                    rep += rp; p += sz; continue
                return False, 0, [], 'state op %02X @%04X' % (c, p) if c != 0xFE else 'state op FE%02X @%04X' % (self.code[p + 1], p)
        return True, frames, rep, ''

    def script_ids(self, T):
        """(entity, script index) pairs whose table entry points at T."""
        return [(e, si) for e in range(self.ne) for si, t in enumerate(self.tabs[e]) if t == T]

    def compact(self, T):
        """Step 3 (called scripts): the shortened version of the script at T -
        its lasting end result only (last position as a teleport, last of each
        character setting, presentation replays, final animation), then STOP.
        Returns (original bytes, new bytes) or None if it can't be done safely:
        branches/calls/var writes, walks we can't convert, kept text, a script
        the engine starts by itself (index 0-3), or a jump into its middle.
        Never for an object (see non_characters): its movement plays as in the
        original (map 22 elevator doors popped open/shut when compacted)."""
        if T in self.no_compact: return None
        if self.entity_at_fast(T) in self.non_characters(): return None
        ids = self.script_ids(T)
        if not ids or any(si < 4 for e, si in ids) or any(e in self.pc_entities for e, si in ids):
            return None
        p = T; rep = []; last_anim = None
        while True:
            if p not in self.ins: return None
            c = self.code[p]
            if c in ENDS: end = p + self.ins[p]; break
            if c in FLOW or c in CALLS or c in RUNS or p in self.keep_text: return None
            if c in (0x42, 0x3F):
                sub = self.code[p + 1]
                if sub == 0x00:
                    if self.walk_teleport(p) is None: return None
                    rep.append(p)
                elif sub != 0x01: return None
            elif c == 0x3C: last_anim = p
            elif self.is_replay(p): rep.append(p)
            elif not self.is_safe(p): return None
            p += self.ins[p]
        if any(T < t < end for t in self.targets): return None
        new = replay_bytes(self, rep)
        if last_anim is not None: new += bytes(self.code[last_anim:last_anim + self.ins[last_anim]])
        # end on the original end instruction, at its original position, with
        # NOPs between: a character rests on its end instruction, and after the
        # party screen (FE5B) reloads the original script it resumes there.
        last = bytes(self.code[p:end])
        if len(new) + len(last) > end - T: return None
        new += b'\x0c' * (end - T - len(new) - len(last)) + last
        return bytes(self.code[T:end]), new

    def check_run(self, p, depth):
        e, si = self.code[p + 1], self.code[p + 2] & 0x1F
        # FD-FF = party slots, 80-BF = a character by number: we can't tell which
        # entity that is, so every party-member entity's script must pass
        ents = self.pc_entities if e >= 0xF0 or 0x80 <= e < 0xC0 else ([e] if e < self.ne else [])
        if not ents: return False, 0, [], 'RUN entity %02X unknown' % e
        if any(ee in self.object_entities for ee in ents):
            return False, 0, [], 'RUN %02X/%d: object (mechanism plays as original)' % (e, si)
        tf = 0; rep = []
        for ee in ents:
            t = self.tabs[ee][si]
            if not t: continue
            ok, f, rp, why = self.pres_only(t, depth)
            if not ok:
                # step 3: an NPC's own script that walks / changes settings can
                # still be skipped if it can be shortened to its end result; the
                # skip then re-issues this RUN (see gen_room)
                if depth == 1 and len(ents) == 1 and self.compact(t):
                    self.compact_runs.add(p)
                    return True, 0, [], ''
                return False, 0, [], 'RUN %02X/%d: %s' % (e, si, why)
            tf = max(tf, f); rep += rp
        return True, tf, rep, ''

def camera_duration(code, p):
    """(literal?, value) of the duration of a camera move (5D 00 / 5E 00).
    5D 00 x z dur flags: dur is a literal when flags & 0x20.
    5E 00 dur: literal when bit 0x8000 is set (value in the low 15 bits)."""
    if code[p] == 0x5D:
        return bool(code[p + 8] & 0x20), u16(code, p + 6)
    raw = u16(code, p + 2)
    return bool(raw & 0x8000), raw & 0x7FFF


# A camera move with duration 0 is instant, and the engine then steps over the
# 2-byte "wait for camera" (5D 01 / 5E 01) that always follows it: the script
# position advances 11 bytes for 5D and 6 for 5E instead of 9 / 4. A replayed
# instant move therefore needs 2 padding bytes after it, or the game lands in
# the middle of the next instruction (that is what froze map 31).
CAMERA_PAD = b'\x0c\x0c'


def instant_camera(code, p):
    """A replayed camera command is always made instant (duration literal 0)
    and padded. Only the instant form (or a later 5E 01 wait) hands the camera
    back to the player: a timed 5E 00 without its 5E 01 leaves the "script
    controls the camera" bit (0x800E411C & 1) set, and the camera stops
    following Serge (map 25 pillar)."""
    b = bytearray(code[p:p + (9 if code[p] == 0x5D else 4)])
    if b[0] == 0x5D:
        b[6] = b[7] = 0; b[8] |= 0x20
    else:
        b[2], b[3] = 0x00, 0x80
    return bytes(b) + CAMERA_PAD


def _prev_ins(room, p):
    for q in range(p - 1, max(-1, p - 12), -1):
        if q in room.ins and q + room.ins[q] == p:
            return q
    return None


def pose_before_release(room, p):
    """The pose change (and its wait of up to 8 frames) directly before a C0
    release, as the original does it; b'' if the C0 has none. The pose change
    is the character's own 3C SET_ANIMATION, or an A9 PLAY_ANIMATION aimed at
    the character being released (Cape Howl, map 62: A9 04 01 80, wait 8, C0 04)."""
    q = _prev_ins(room, p); wait = b''
    if q is not None and room.code[q] == 0x2D and room.ins[q] == 3 and room.code[q + 1] <= 8:
        wait = bytes(room.code[q:q + 3]); q = _prev_ins(room, q)
    if q is None:
        return b''
    if room.code[q] == 0x3C or (room.code[q] == 0xA9 and room.code[q + 1] == room.code[p + 1]):
        return bytes(room.code[q:q + room.ins[q]]) + wait
    return b''


def replay_bytes(room, rep):
    # keep the last of each kind, in order of last occurrence
    last = {}
    for p in rep:
        c = room.code[p]
        if c == 0x88: k = ('song',)
        elif c == 0xA8: k = ('fade',)
        elif c in (0x80, 0x81): k = ('layer', room.code[p + 1], room.code[p + 2])
        elif c == 0x36: k = ('vis', room.code[p + 2])     # 36 on/off ENTITY: one per character
        elif c == 0x75: k = ('bganim', room.code[p + 1], room.code[p + 2])
        elif c == 0x35: k = ('op35', room.code[p + 2])
        elif c in (0x25, 0x26, 0x42, 0x3F): k = ('pos',)
        elif c in ACTOR_SET: k = ('act', c, room.code[p + 1] if room.ins[p] > 1 else None)
        elif c == 0xC0: k = ('animrel', room.code[p + 1])
        elif c in (0x5D, 0x5E):
            if room.code[p + 1] != 0x00: continue      # 01 = wait for the camera: not replayed
            k = ('camera',)
        elif c == 0xFE and room.code[p + 1] == 0x22: k = ('fxvol', room.code[p + 2])
        elif c == 0xFE and room.code[p + 1] == 0x1D: k = ('musvol',)
        else: continue
        last[k] = p
    out = b''
    for k, p in sorted(last.items(), key=lambda kv: kv[1]):
        if room.code[p] in (0x42, 0x3F):
            out += room.walk_teleport(p); continue
        if room.code[p] == 0xC0:
            out += pose_before_release(room, p)
        out += room.code[p:p + room.ins[p]]
        if k == ('camera',):
            out = out[:len(out) - room.ins[p]] + instant_camera(room.code, p)
    return out

ALL_CUTSCENES = True   # False = only story/recruit events (SCENARIO_FLAG / party / roster)

def item_interaction(ops):
    """A chest or pickup: gives an item/money, no story change, no speaker
    lines (E3), at most 8 text boxes (the common chest template has 7: the
    variants for how many you already carry). Longer scripts that give
    something are conversations. Item interactions get no skips and keep all
    their text (map 55 feather chest)."""
    return (any(o in GIVES for o in ops) and not any(o in STORY_OPS for o in ops)
            and 0xE3 not in ops and sum(1 for o in ops if o == 0xE0) <= 8)


# story flag, roster/party changes, recruitment, movies
STORY_OPS = {0x6C, 0x96, 0x7B, 0x7D, 0x97, 0x7E, 0xD4, 0xDC}

def event_segments(room):
    for seg in room.segs:
        ops = [room.code[p] for p in seg]
        story = any(o in STORY_OPS for o in ops)
        talk = any(o in (0xE0, 0xE3) for o in ops)
        cutscene = 0x2C in ops or 0x2B in ops
        # Interaction rule: a script with no dialogue and no story change
        # (pushing a boulder, a switch, the pillar, a door) is gameplay the
        # player started, not a cutscene - it plays exactly as in the original.
        # chests / pickups are interactions too (see item_interaction)
        if story or (ALL_CUTSCENES and cutscene and talk and not item_interaction(ops)):
            yield seg

def starts_disabled(room, seg):
    # controls already taken away by another script (e.g. room INIT) if the
    # first control opcode in this segment is ENABLE (2B)
    for p in seg:
        if room.code[p] == 0x2C: return False
        if room.code[p] == 0x2B: return True
    return False

def gen_room(script, min_frames=20, msgs=None):
    """Wrapper: generate, then make sure every RUN of a shortened script is
    inside a skip; if not, don't shorten that script and generate again."""
    room = Room(script, msgs)
    while True:      # ends: each round adds at least one script to no_compact
        room.compact_runs = set()
        room_, patches, notes = _gen_room(room, min_frames)
        used = {}
        for pt in patches:
            for q in pt['runs']:
                T = room.tabs[room.code[q + 1]][room.code[q + 2] & 0x1F]
                used.setdefault(T, []).append(pt)
        bad = set()
        for T in used:
            ids = room.script_ids(T)
            refs = [q for q in room.ins if room.code[q] in RUNS and
                    (room.code[q + 1], room.code[q + 2] & 0x1F) in ids]
            covered = set().union(*(pt['reach'] for pt in patches))
            if any(q not in covered for q in refs): bad.add(T)
        if not bad: break
        room.no_compact |= bad
    for T in sorted(used):
        orig, new = room.compact(T)
        patches.append({'off': T, 'K': T, 'expect': orig.hex(), 'new': new.hex(), 'frames': 0,
                        'dialogs': 0, 'calls': 0, 'replayed': len(new), 'stopped_by': None,
                        'runs': [], 'reach': set(), 'compacted': True})
    return room, patches, notes


def _gen_room(room, min_frames=20):
    """script: decompressed room script bytes (or RoomScript).
    Returns (room, patches, notes). Each patch: off, K (jump target), expect
    (original bytes), new (trampoline bytes), frames, dialogs, calls, replayed,
    stopped_by (why the stretch ended early, if it did)."""
    patches = []; notes = []
    for seg in event_segments(room):
        i = 0
        disabled = starts_disabled(room, seg)
        stop_at = None
        while i < len(seg):
            p = seg[i]; c = room.code[p]
            if c == 0x2C: disabled = True
            if c == 0x2B: disabled = False
            # a run can start right after a non-skippable instruction, inside a cutscene
            forced = p == stop_at   # last stretch stopped here: treat as a boundary
            # never while the player has control: that's gameplay, e.g. an enemy's
            # cooldown WAIT after you run from it (bat in map 23)
            if not disabled or (not forced and room.is_safe(p) and i > 0 and room.is_safe(seg[i - 1])):
                i += 1; continue
            if not forced and (room.is_safe(p) or c in FLOW or c in CALLS or c in RUNS):
                i += 1; continue
            # p is a boundary; candidate run starts at the next instruction
            if i + 1 >= len(seg): break
            S0 = seg[i + 1]
            j = i + 1; frames = 0; rep = []; dialogs = 0; bad = None
            while j < len(seg):
                q = seg[j]; cq = room.code[q]
                if cq in ENDS: break
                if room.is_safe(q):
                    if cq == 0x2D and room.code[q + 2] & 0x80: frames += u16(room.code, q + 1) & 0x7FFF
                    if cq in (0xE0, 0xE3): dialogs += 1
                    if room.is_replay(q): rep.append(q)
                    j += 1; continue
                if cq in CALLS:
                    ok, f, rp, why = room.pres_only(u16(room.code, q + 1))
                    if not ok: bad = why; break
                    frames += f; rep += rp; j += 1; continue
                if cq in RUNS:
                    ok, f, rp, why = room.check_run(q, 1)
                    if not ok: bad = why; break
                    if cq == 0x09: frames += f
                    rep += rp; j += 1; continue
                if 0x10 <= cq <= 0x21 and room.var_local_to(u16(room.code, q + 1), room.entity_at(q)):
                    j += 1; continue    # checked again below once the window is known
                if cq in FLOW and cq != 0x01:
                    j += 1; continue
                if cq == 0x01:
                    j += 1; continue
                break
            if j >= len(seg): i = j; continue
            K = seg[j]; stop_at = K
            # choice box: land on its text, not on E1
            while j > i + 1 and room.code[K] == 0xE1 or (j > i + 1 and room.code[seg[j - 1]] in (0x62, 0x9E) and room.code[K] in (0xE0, 0xE3)):
                j -= 1; K = seg[j]
            # branches inside [S0, K) must stay inside [S0, K]
            # (repeat until stable: shortening the stretch can leave an earlier
            # "if" pointing outside it - map 65 Kid choice: cutting at the
            # answer-0 JUMP left the answer check inside, so Refuse was ignored)
            while True:
                window = [q for q in seg if S0 <= q < K]
                for q in window:
                    t = jump_target(room.code, q)
                    if t is not None and not (S0 <= t <= K):
                        bad = bad or 'branch @%04X leaves run (-> %04X)' % (q, t); K = q; break
                else:
                    break
            window = [q for q in seg if S0 <= q < K]
            # a room variable written inside the window may only be skipped if
            # nothing in this script reads or writes it outside the window
            # Join rule: if code outside the stretch jumps into the middle of it
            # (e.g. the other answer of a choice rejoining), end the stretch at
            # that join point; a new stretch starts there and covers both paths
            # (map 38 pier: answer 0 jumped into a skipped stretch and ran 5 s
            # of original waits).
            joins = [t for t in room.targets if S0 < t < K and
                     any(not (S0 <= src < K) for src in room.targets[t])]
            if joins:
                bad = bad or 'another path joins at %04X' % min(joins); K = min(joins)
                window = [q for q in seg if S0 <= q < K]
            # Branch rule: a stretch that crosses an "if" must not replay
            # character settings or positions (they may come from the path the
            # game didn't take): stop at the first conditional instead.
            conds = [q for q in window if room.code[q] in FLOW and room.code[q] != 0x01]
            if conds and any(room.code[q] in ACTOR_SET or room.code[q] in (0x42, 0x3F)
                             for q in window if q > conds[0] and room.is_replay(q)):
                bad = bad or 'character replay across a branch'; K = conds[0]
                window = [q for q in seg if S0 <= q < K]
            for q in window:
                cq = room.code[q]
                if cq in (0x42, 0x3F) and room.code[q + 1] == 0x01 and not any(
                        room.code[q2] == cq and room.code[q2 + 1] == 0x00 for q2 in window if q2 < q):
                    bad = bad or 'wait for a walk that started before the stretch'; K = q; break
                if 0x10 <= cq <= 0x21 and not room.is_safe(q):
                    pat = room.code[q + 1:q + 3]
                    if any(pat in room.code[x:x + n] for x, n in room.ins.items() if not (S0 <= x < K)):
                        bad = bad or 'var %04X used outside the stretch' % u16(room.code, q + 1); K = q; break
            window = [q for q in seg if S0 <= q < K]
            if K in seg: j = seg.index(K); stop_at = K
            if not window: i = j; stop_at = K; continue
            # recompute stats for the final window, over the code the game can
            # actually run from S0 (following jumps) - not everything between
            # S0 and K, which may include another path's code after a JUMP
            reach = set(); todo = [S0]
            while todo:
                q = todo.pop()
                if q in reach or not (S0 <= q < K) or q not in room.ins: continue
                reach.add(q); cq = room.code[q]
                t = jump_target(room.code, q)
                if cq == 0x01:
                    todo.append(t); continue
                if cq in ENDS: continue
                if t is not None: todo.append(t)
                todo.append(q + room.ins[q])
            window = [q for q in window if q in reach]
            frames = 0; dialogs = 0; rep = []; calls = 0; issue = []
            for q in window:
                cq = room.code[q]
                if cq == 0x2D and room.code[q + 2] & 0x80: frames += u16(room.code, q + 1) & 0x7FFF
                if cq in (0xE0, 0xE3): dialogs += 1
                if room.is_replay(q): rep.append(q)
                if cq in CALLS:
                    ok, f, rp, why = room.pres_only(u16(room.code, q + 1)); frames += f; rep += rp; calls += 1
                if cq in RUNS:
                    ok, f, rp, why = room.check_run(q, 1)
                    if cq == 0x09: frames += f
                    rep += rp; calls += 1
                    if q in room.compact_runs: issue.append(q)
            runs_bytes = b''.join(bytes(room.code[q:q + 3]) for q in issue)
            tramp = replay_bytes(room, rep) + runs_bytes + bytes([0x01, K & 0xFF, K >> 8])
            space = K - S0
            snd_parts = []
            for q in window:
                if room.code[q] in SOUNDS:
                    b = room.code[q:q + room.ins[q]]
                    if b not in snd_parts: snd_parts.append(b)    # each distinct sound once
            snd = b''.join(snd_parts)
            if K in seg and leads_to_exit(room, seg, seg.index(K)):
                snd = b''    # leaving the room: drop sounds and volume changes
                rep = [q for q in rep if not (room.code[q] == 0xFE and room.code[q + 1] in REPLAY_FE)]
                tramp = replay_bytes(room, rep) + runs_bytes + bytes([0x01, K & 0xFF, K >> 8])
            if snd and len(snd) + len(tramp) <= space:
                tramp = snd + tramp
            worth = frames >= min_frames or dialogs >= 3 or calls >= 2
            if not worth:
                i = j; continue
            if len(tramp) > space:
                notes.append((S0, K, 'trampoline %d bytes does not fit in %d' % (len(tramp), space))); i = j; continue
            # no branch from anywhere may land inside the trampoline (except S0)
            hit = [t for t in room.targets if S0 < t < S0 + len(tramp)]
            if hit:
                notes.append((S0, K, 'branch target inside trampoline %s' % [hex(x) for x in hit])); i = j; continue
            patches.append({'off': S0, 'K': K, 'expect': room.code[S0:S0 + len(tramp)].hex(),
                            'new': tramp.hex(), 'frames': frames, 'dialogs': dialogs, 'calls': calls,
                            'replayed': len(tramp) - 3, 'sounds': len(snd) if tramp.startswith(snd) and snd else 0, 'stopped_by': bad or '',
                            'runs': issue, 'reach': reach})
            i = j
    return room, patches, notes

