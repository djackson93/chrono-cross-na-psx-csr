"""Room message text (archive subfile 8, sszl-compressed).

Layout: a table of 8-byte entries (u16 offset, u8, u8, u32 box size) - the
first offset is the table size, so it gives the message count - then the
messages. Text is one byte per character (lowercase a = 0x4C ...), with
codes: 00 end, 01 new line, 02 new page; 04/05/08/18 take one argument byte
(08 xx = a character's name, 04 xx = a pause, 05 xx = colour).

In game the whole subfile sits in RAM at the address stored at 0x800E41B8.

Choice rule: a choice box (E0/E4 followed by E1 CHOICE) shows its message,
and the options are on its last page; the E1 line numbers count from that
page (after the page's leading new line). Several choice messages carry
pages of dialogue before the question (Kid in Termina). Trimming the message
to its last page leaves only the question and options, with the same line
numbering, so the choice works as before.
"""
import struct
from .sszl import decompress

ARG = {0x04, 0x05, 0x08, 0x12, 0x18}   # 12 xx = dictionary word


def messages(sec):
    n = struct.unpack_from('<H', sec, 0)[0] // 8
    offs = [struct.unpack_from('<H', sec, i * 8)[0] for i in range(n)]
    return offs, [sec[offs[i]:(offs[i + 1] if i + 1 < n else len(sec))] for i in range(n)]


def tokens(t):
    i = 0
    while i < len(t):
        if t[i] == 0:
            yield i, 0; return
        yield i, t[i]
        i += 2 if t[i] in ARG else 1


def trim_to_last_page(t):
    """bytes up to and including the terminating 00, trimmed; None if one page"""
    tk = list(tokens(t))
    ends = [i for i, x in tk if x == 0]
    pages = [i for i, x in tk if x == 2]
    if not ends or not pages:
        return None
    end = ends[0]
    last = t[pages[-1] + 1:end]
    if last[:1] == b'\x01':
        last = last[1:]
    return t[:end + 1], last + b'\x00'


def choice_trims(room, sec, skip_entities=()):
    """[(msg index, original bytes, new bytes)] for this room's choice messages
    that have pages before the question. A message also shown without a
    choice somewhere in the room is left alone."""
    c = room.code
    offs, msgs = messages(sec)
    choice, other = set(), set()
    for a, ln in room.ins.items():
        op = c[a]
        if op in (0xE0, 0xE3, 0xE4):
            m = struct.unpack_from('<H', c, a + (1 if op == 0xE0 else 2))[0]
            nxt = c[a + ln] if a + ln < len(c) else None
            if room.entity_at(a) in skip_entities:
                other.add(m); continue      # untouched entity: leave its messages alone
            (choice if (op in (0xE0, 0xE4) and nxt == 0xE1) else other).add(m)
    out = []
    for m in sorted(choice - other):
        if m >= len(msgs):
            continue
        r = trim_to_last_page(msgs[m])
        if r:
            out.append((m, r[0], r[1]))
    return out


def room_section(full, offs):
    return decompress(full[offs[8]:offs[9]])
