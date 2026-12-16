# Sharing what you find

A lot of the game's script language is still unknown, and that's fine: the
editor and the decompiler label those parts as unknown instead of guessing.
If you work one out, share it so everyone's tools show it.

## Where the knowledge lives

| File | What |
|---|---|
| `csr/knowledge.json` | one entry per opcode: name, **status**, description, source |
| `csr/opcodes.json` | instruction lengths (what the decoder needs to step over an instruction) and the original cc_fd names |
| `csr/knowledge.py` | message characters (`CHARS`) and text codes |
| `docs/FINDINGS.md` | RAM addresses, variables, file formats, longer explanations |

Status values:

- **known**: checked in the game (handler disassembled, or behaviour
  observed with the bridge).
- **guessed**: from how scripts use it, or a name from cc_fd that nobody
  here has checked.
- **unknown**: not worked out. Anything with a placeholder name (`op8D`)
  and no entry counts as unknown.

## How to share

Any of these works:

1. **From the editor**: click an instruction → *Share a finding*, or open
   *Unknowns* and click an opcode. Fill in the form; *Open GitHub issue*
   creates the issue with everything filled in.
2. **GitHub issue**: New issue → "Finding" template.
3. **Pull request**: add or change the entry in `csr/knowledge.json`
   yourself:

```json
"8C": {
  "name": "SET_TALK_SIZE",
  "status": "known",
  "desc": "8C w 80 h 80: size of the area where you can talk to / touch this character.",
  "source": "bridge test map 165: changing w changed the talk range"
}
```

Always say **how you know** (the `source`): a handler address, a bridge
test, a savestate comparison. "Seems to" is fine; mark it `guessed`.

## Good ways to work one out

- **Read the handler**: main opcode table at RAM `0x800E18D0` (4 bytes per
  opcode), `FE xx` table at `0x800E16B8`. Disassemble from a RAM dump
  (`python -m csr.state_ram x.State ram.bin`). What it writes tells you a
  lot: only the current actor (pointer at `0x1F800004`), script variables
  (calls `0x800B5B98`), sound code, global field state.
- **Change it and watch** with the bridge ([BRIDGE.md](BRIDGE.md)): poke
  a different argument into a room's script in RAM, play the scene, compare
  screenshots or `peek` the actor block / variables before and after.
- **Compare uses**: the *Unknowns* list counts how often each opcode
  appears; look at several rooms that use it and what surrounds it.

## Changing an instruction length

If you find that an opcode's length is wrong (the decoder shows `??` or
everything after it looks garbled), fix it in `csr/opcodes.json` or in
`length()` in `csr/script.py`, and say how you checked it (e.g. the script
position seen at runtime with the bridge's `status`). Length fixes change
what the CSR can skip all over the game, so rebuild and compare
`build/event_skips.csv` before and after.
