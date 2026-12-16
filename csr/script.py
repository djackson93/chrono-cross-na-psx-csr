"""Chrono Cross field-script decoder.

A room's field script is bytecode run by the game's script interpreter
(main opcode table at 0x800E18D0 in RAM, FE-prefixed table at 0x800E16B8).
Each opcode is one byte, followed by fixed-size arguments. A few opcodes change
length depending on their first argument; those rules are in `length()` below.

Opcode names and base lengths are in opcodes.json. They started from the
cc_fd project by Orlha (https://github.com/Orlha/cc_fd) and were corrected
against the game itself (handlers disassembled from RAM, script positions
observed at runtime). Corrections are marked "verified" below.

Argument encoding used by many opcodes: a 16-bit value with bit 15 set is a
constant (value & 0x7FFF); with bit 15 clear it's a script variable index.
"""
import json, os

_HERE = os.path.dirname(os.path.abspath(__file__))
_T = json.load(open(os.path.join(_HERE, 'opcodes.json')))
MAIN = {int(k, 16): v for k, v in _T['main'].items()}
SUB = {0xFE: {int(k, 16): v for k, v in _T['fe'].items()},
       0x61: {int(k, 16): v for k, v in _T['sub61'].items()},
       0x91: {int(k, 16): v for k, v in _T['sub91'].items()}}


def u16(code, p):
    return code[p] | (code[p + 1] << 8)


def length(code, p):
    """Length in bytes of the instruction at p, or None if unknown."""
    op = code[p]
    a1 = code[p + 1] if p + 1 < len(code) else 0
    if op in SUB:                       # prefix opcodes: FE xx, 61 xx, 91 xx
        e = SUB[op].get(a1)
        if e is None or e['len'] is None:
            return None
        n = e['len']
        if op == 0xFE and a1 == 0x45: n = 5 if code[p + 2] != 0 else 3
        if op == 0xFE and a1 == 0x65: n = 4 if code[p + 2] == 0 else 2   # CHANGE_DISC
        return 1 + n
    e = MAIN.get(op)
    if e is None:
        return None
    n = e['len']
    # argument-dependent lengths (mode byte selects "start" vs "wait" forms)
    if op == 0x3F: n = 9 if a1 == 0 else 2        # WALK_TO
    elif op == 0x40: n = 11 if a1 == 0 else 2     # WALK_TO_2
    elif op == 0x5B: n = 11 if a1 == 0 else 2
    elif op == 0x42: n = 2 if a1 == 1 else 9      # WALK_TO_POSITION
    elif op == 0x43: n = 2 if a1 == 1 else 11     # WALK_TO_POSITION_2
    elif op == 0x44: n = 3                        # verified: 44 00 80 / 44 01 80 at runtime (cc_fd says 6)
    elif op == 0x45: n = 8
    elif op == 0x46: n = 2 if a1 == 1 else 6      # MOVE
    elif op == 0x5C: n = 2 if (a1 & 3) == 3 else 11
    elif op == 0x5D: n = 9 if a1 == 0 else 2      # verified: SET_CAMERA_POSITION set (9) / wait (2) (cc_fd says 11)
    elif op == 0x5E: n = 4 if a1 == 0 else 2      # SET_CAMERA_TO_ACTOR
    elif op == 0x90:
        if a1 == 0: n = 4
        elif a1 in (1, 2, 3): n = 2
        else: return None
    elif op == 0xB2:                              # verified: B2 01 is 4 bytes at runtime
        if a1 == 0: n = 2
        elif a1 == 1: n = 4
        else: return None
    elif op == 0xBA: n = 8 if a1 == 0 else 2
    elif op == 0xBF: n = 5 if a1 == 0 else 2
    elif op == 0xC1: n = 2 if a1 == 1 else 5      # LOAD_ANIMATION
    elif op == 0xC6: n = 6 if a1 == 0 else 10     # PLAY_SOUNDFX
    elif op == 0xDD: n = 4 if a1 == 0 else 2
    return n


def name(code, p):
    op = code[p]
    if op in SUB:
        e = SUB[op].get(code[p + 1], {'name': '?'})
        return '%02X %s' % (op, e['name'])
    return MAIN.get(op, {'name': '?'})['name']


def val(v):
    return str(v & 0x7FFF) if v & 0x8000 else 'var[%04X]' % v


def pretty(code, p):
    """Human-readable form for the opcodes that matter most when editing."""
    op = code[p]
    try:
        if op == 0x01: return 'JUMP %04X' % u16(code, p + 1)
        if op == 0x05: return 'CALL %04X' % u16(code, p + 1)
        if op == 0x02: return 'IF_JUMP var[%04X] (cmp %02X) %d else-> %04X' % (u16(code, p + 1), code[p + 5], u16(code, p + 3), u16(code, p + 6))
        if op in (0x69, 0x6A, 0x6B):
            return 'if %s %s SCENARIO_FLAG jump %04X' % (val(u16(code, p + 1)), {0x69: '==', 0x6A: '<', 0x6B: '!='}[op], u16(code, p + 3))
        if op == 0x6C: return 'SCENARIO_FLAG = %s' % val(u16(code, p + 1))
        if op == 0x2D: return 'WAIT(%s)' % val(u16(code, p + 1))
        if op == 0x11: return 'var[%04X] = true' % u16(code, p + 1)
        if op == 0x12: return 'var[%04X] = false' % u16(code, p + 1)
        if op == 0x10: return 'var[%04X] = %s' % (u16(code, p + 1), code[p + 3:p + 6].hex(' '))
        if op == 0xE0: return 'DIALOG(msg %04X)' % u16(code, p + 1)
        if op == 0xE3: return 'CHARACTER_DIALOG(speaker %02X, msg %04X)' % (code[p + 1], u16(code, p + 2))
        if op == 0xE2: return 'WAIT_DIALOG'
        if op == 0xE1: return 'CHOICE(%02X)' % code[p + 1]
        if op == 0x5A: return 'SET_NEXT_ROOM(%s, %s)' % (val(u16(code, p + 1)), val(u16(code, p + 3)))
        if op == 0xDC: return 'SET_ROOM_AFTER_MOVIE(%s, %s)' % (val(u16(code, p + 1)), val(u16(code, p + 3)))
        if op in (0x7E, 0xD4): return 'PLAY_MOVIE(%d)' % code[p + 1]
        if op == 0x7F: return 'WAIT_MOVIE'
        if op == 0x88: return 'PLAY_SONG(%s)' % val(u16(code, p + 1))
        if op == 0x7B: return 'ADD_CHARACTER_TO_PARTY(%s)' % val(u16(code, p + 1))
        if op == 0x96: return 'ADD_CHARACTER_TO_ROSTER(%s)' % val(u16(code, p + 1))
        s16 = lambda q: (lambda v: v - 0x10000 if v & 0x8000 else v)(u16(code, q))
        if op == 0x25: return 'TELEPORT(x=%d, z=%d)' % (s16(p + 1), s16(p + 3))
        if op == 0x26: return 'TELEPORT(x=%d, y=%d, z=%d)' % (s16(p + 1), s16(p + 3), s16(p + 5))
        if op in (0x42, 0x43):
            if code[p + 1] == 1: return 'WAIT_FOR_WALK'
            return 'WALK_TO(x=%d, z=%d)' % (s16(p + 2), s16(p + 4))
        if op in (0x3F, 0x40):
            if code[p + 1] == 1: return 'WAIT_FOR_WALK'
            return 'WALK_TO(x=%d, y=%d, z=%d)' % (s16(p + 2), s16(p + 4), s16(p + 6))
        if op == 0x30: return 'FACE(%s)' % (hex(u16(code, p + 1) & 0x7FFF) if code[p + 2] & 0x80 else val(u16(code, p + 1)))
        if op == 0x36: return '%s(entity %02X)' % ('SHOW' if code[p + 1] else 'HIDE', code[p + 2])
        if op == 0x41: return 'SET_MOVEMENT_SPEED(%s)' % val(u16(code, p + 1))
        if op == 0x3C: return 'SET_ANIMATION(%s)' % val(u16(code, p + 1))
        if op == 0xA8: return '%s(%s frames)' % ('FADE_OUT' if code[p + 1] else 'FADE_IN', val(u16(code, p + 2)))
        if op == 0xA9: return 'PLAY_ANIMATION(entity %02X, anim %s)' % (code[p + 1], val(u16(code, p + 2)))
        if op == 0xC0: return 'RELEASE_ANIMATION(entity %02X)' % code[p + 1]
        if op == 0xC4: return 'WAIT_ANIMATION(entity %02X)' % code[p + 1]
        if op == 0x2B: return 'ENABLE_CONTROLS'
        if op == 0x2C: return 'DISABLE_CONTROLS'
        if op == 0x3B: return 'STOP_SCRIPT_EXEC'
        if op == 0x00: return 'STOP'
        if op == 0x0D: return 'RETURN'
        if op == 0x0C: return 'NOP'
        if op == 0x85: return 'WAIT_PARTY_SPLIT'
        if op == 0x86: return 'PARTY_REGROUP(%d)' % code[p + 1]
        if op == 0x94: return 'if character %s not in party jump %04X' % (val(u16(code, p + 1)), u16(code, p + 3))
        if op == 0x15: return 'var[%04X] |= %s' % (u16(code, p + 1), val(u16(code, p + 3)))
        if op == 0x13: return 'var[%04X] += %s' % (u16(code, p + 1), val(u16(code, p + 3)))
        if op == 0x14: return 'var[%04X] -= %s' % (u16(code, p + 1), val(u16(code, p + 3)))
        if op == 0x17: return 'var[%04X]++' % u16(code, p + 1)
        if op == 0x18: return 'var[%04X]--' % u16(code, p + 1)
        if op == 0x5E and code[p + 1] == 1: return 'CAMERA_BACK_TO_PLAYER / WAIT'
        if op == 0x5E: return 'CAMERA_TO_ACTOR(%s frames)' % val(u16(code, p + 2))
        if op == 0x5D and code[p + 1] == 1: return 'WAIT_CAMERA'
        if op == 0xFE and code[p + 1] == 0x1D: return 'MUSIC_VOLUME(to %s over %s frames)' % (val(u16(code, p + 4)), val(u16(code, p + 2)))
        if op == 0xB2: return 'LINEUP_OVERRIDE_%s' % ('ON' if code[p + 1] else 'OFF')
        if op in (0x07, 0x08, 0x09):
            return '%s(entity %02X, script %d)' % ({7: 'RUN_ENTITY_SCRIPT_ASYNC', 8: 'RUN_ENTITY_SCRIPT_UNKMODE', 9: 'RUN_ENTITY_SCRIPT_BLOCKING'}[op], code[p + 1], code[p + 2] & 0x1F)
    except IndexError:
        pass
    return name(code, p)


class RoomScript:
    """A decompressed room script file (subfile 3 of a room archive).

    Layout: 0x80-byte header, u32 entity count N, N tables of 32 u16 script
    pointers (0x40 bytes each; slot 0 INIT, 1 UPDATE, 2 ON_ACTION (talk),
    3 ON_COLLISION, others called by RUN_ENTITY_SCRIPT), then the bytecode.
    Script pointers and all jump targets are offsets from the start of the
    bytecode. In RAM the game keeps the same bytes minus the 0x80 header;
    the bytecode start is stored at 0x800E14B8.
    """
    def __init__(self, data):
        self.data = data
        self.ne = int.from_bytes(data[0x80:0x84], 'little')
        self.base = 0x84 + self.ne * 0x40
        self.code = data[self.base:]
        self.tabs = ([[u16(data, 0x84 + e * 0x40 + 2 * i) for i in range(32)] for e in range(self.ne)]
                     if self.valid() and len(data) >= self.base else [])

    def valid(self):
        return 0 < self.ne < 80

    def segments(self):
        """Decode each stretch between consecutive script pointers.
        Yields lists of instruction offsets (decoding stops at an unknown opcode)."""
        ptrs = sorted(set(p for t in self.tabs for p in t if p))
        ptrs = [p for p in ptrs if p < len(self.code)] + [len(self.code)]
        for a, b in zip(ptrs, ptrs[1:]):
            p, seg = a, []
            while p < b:
                n = length(self.code, p)
                if n is None:
                    break
                seg.append(p)
                p += n
            yield seg

    def listing(self, start, end):
        p, out = start, []
        while p < end:
            n = length(self.code, p)
            if n is None:
                out.append('  %04X: %-34s ?? (unknown opcode)' % (p, self.code[p:p + 8].hex(' ')))
                p += 1
                continue
            out.append('  %04X: %-34s %s' % (p, self.code[p:p + n].hex(' '), pretty(self.code, p)))
            p += n
        return '\n'.join(out)
