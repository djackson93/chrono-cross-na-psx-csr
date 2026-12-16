# Testing

## In BizHawk with the CSR Lua script (recommended while developing)

This applies the same patches as the disc build, live, on an **unpatched**
disc, and logs anything that slips through.

1. Build the table: `python -m csr.build --disc1 disc1.bin --out build --no-disc`
2. Put `lua/cc_csr.lua` and `build/cc_csr_table.lua` in one folder and set
   `LUA_DIR` at the top of `cc_csr.lua` to that folder.
3. In BizHawk: Tools > Lua Console > open `cc_csr.lua`. Start it before you
   pick New Game or load a state.

The overlay shows the room and what was applied, e.g.
`file 434 / map 22: 41 text boxes, 2 of 2 event skips`.
`script not in table` means a room script the table doesn't know.

The log (`csr_text_log.txt` in the same folder) gets one line each time a
character's script is waiting on a text box:

```
file 599 / map 77  MAP_ID 77  scen 116  slot 6  pc 0274  TEXT  [.. E3 07 05 00 00] >E2 ...
```

- `TEXT` = a text box that wasn't removed. The bytes before `>` show what
  opened it. Usually this means the decoder misread an opcode length earlier
  in that script; fixing it removes text all over the disc.
- `CHOICE` = a choice box, kept on purpose.

## Driving the game from a script

For anything longer than a few presses, use the bridge ([BRIDGE.md](BRIDGE.md)): it loads states, presses buttons, takes screenshots and reads RAM, and can compare the patched and original scene from the same savestate.

## When something breaks

Note the overlay line and save a state **while it's broken**, plus one just
before if you can. A savestate is a full RAM dump:

```
python -m csr.state_ram broken.State ram.bin
python -m csr.decompile --ram ram.bin --range 0200-0300
```

Useful RAM addresses for looking at a stuck state are in FINDINGS.md (each
character's script position is at actor + 0x228).

## The patched disc

`python -m csr.build ...` checks the disc it writes: every changed sector
gets valid EDC/ECC, and every patched room script is read back from the new
image and compared. Play-testing still matters; see KNOWN-ISSUES.md for what
has been tried.
