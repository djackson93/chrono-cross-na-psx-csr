"""What is known about each opcode and message character.

csr/knowledge.json holds hand-written knowledge (name, status, description,
source). Anything not in it falls back to csr/opcodes.json (names from the
cc_fd project): a real name there counts as "guessed", a placeholder name
(opXX, ?) as "unknown".

To share something you found, see docs/CONTRIBUTING-FINDINGS.md.
"""
import json
import os

from .script import MAIN, SUB

_HERE = os.path.dirname(os.path.abspath(__file__))
_K = json.load(open(os.path.join(_HERE, 'knowledge.json')))


def opcode_key(code, p):
    """('main', 'XX') or ('fe', 'XX') for the instruction at p."""
    if code[p] == 0xFE and p + 1 < len(code):
        return 'fe', '%02X' % code[p + 1]
    return 'main', '%02X' % code[p]


def info(code, p):
    tab, k = opcode_key(code, p)
    return lookup(tab, k)


def lookup(tab, k):
    e = _K.get(tab, {}).get(k)
    if e:
        return dict(e, table=tab, op=k)
    if tab == 'fe':
        base = SUB[0xFE].get(int(k, 16))
    else:
        base = MAIN.get(int(k, 16))
    nm = (base or {}).get('name', '?')
    plain = nm.split('(')[0].strip()
    unknown = (not base) or plain.startswith('op') or plain in ('?', '??', '')
    return {'name': (nm.replace('(…)', '').replace('…', '..') if not plain else plain) or '?', 'status': 'unknown' if unknown else 'guessed',
            'desc': '' if unknown else 'Name from the cc_fd project; not checked in this project.',
            'source': '' if unknown else 'cc_fd', 'table': tab, 'op': k}


# Message characters. Confirmed by decoding the game's own dialogue.
CHARS = {0x20: ' ', 0x26: '.', 0x67: '!', 0x6D: ':', 0x6E: '?', 0x73: "'", 0xDB: ','}
CHARS.update({0x28 + i: str(i) for i in range(10)})
CHARS.update({0x32 + i: chr(65 + i) for i in range(26)})
CHARS.update({0x4C + i: chr(97 + i) for i in range(26)})
ARG = {0x04, 0x05, 0x08, 0x12, 0x18}
# 08 xx character-name codes: the name table in the game executable (SLUS_010.41)
NAMES = dict(enumerate('Serge Kid Guile Norris Nikki Viper Riddel Karsh Zoah Marcy Korcha Luccia Poshul Razzly '
                       'Zappa Orcha Radius Fargo Macha Glenn Leena Miki Harle Janice Draggy Starky Sprigg Mojo '
                       'Turnip NeoFio Greco Skelly Funguy Irenes Mel Leah Van Sneff Steena Doc Grobyc Pierre '
                       'Orlha Pip Pip Pip Pip Pip Pip Lynx'.split()))


def decode_text(t):
    """Readable form of one message. Unknown bytes are shown as <xx>."""
    out, i = [], 0
    while i < len(t):
        c = t[i]
        if c == 0:
            break
        if c == 0x01:
            out.append('\n')
        elif c == 0x02:
            out.append('\n\n')
        elif c in ARG and i + 1 < len(t):
            a = t[i + 1]
            if c == 0x08:
                out.append('{%s}' % NAMES.get(a, 'name %02X' % a))
            elif c == 0x04:
                out.append('{pause %d}' % a)
            elif c == 0x05:
                out.append('{colour %d}' % a)
            elif c == 0x12:
                out.append('{word %02X}' % a)
            else:
                out.append('{%02X %02X}' % (c, a))
            i += 1
        elif c == 0x10:
            out.append('{number input}')
        elif c == 0x0B:
            out.append('{value}')
        elif c in CHARS:
            out.append(CHARS[c])
        else:
            out.append('<%02x>' % c)
        i += 1
    return ''.join(out)
