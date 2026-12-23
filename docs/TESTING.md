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

## The usual loop (how scenes get done now)

1. Play up to the scene in BizHawk with `cc_csr.lua` and `cc_bridge.lua`
   running, and make savestates: just before the room, just before the
   scene starts, and anywhere it goes wrong.
2. Describe what should happen (or what went wrong) to the person or AI
   making the patches. With the bridge running they can load your
   savestates, press buttons, take screenshots and read RAM themselves
   ([BRIDGE.md](BRIDGE.md)), so a slot number plus "it softlocks after the
   second text box" is usually enough.
3. The patch goes into `csr/editor_patches.json` (from the editor or by
   hand), the table is rebuilt with `--no-disc`, copied to the Lua folder
   and BizHawk is told to `reload_csr`. The editor's **Build & send** does
   all three.
4. Replay from a savestate taken **before entering the room** (a savestate
   made inside the room keeps the old script).
5. When it plays right, push the changed files (`csr/editor_patches.json`,
   `csr/locked.json`, plus any code) and lock the room.

## Locking tested rooms

Once a room has been played and approved, **lock** it. A locked room is
built from a snapshot of its patches, so later changes to the automatic
rules (or to other rooms) can't change it by accident.

```
python -m csr.lock --disc1 disc1.bin --maps 307 --why "Devas fight, tested 2026-12-22"
python -m csr.lock --disc1 disc1.bin --visits "D:/.../bridge/visits.txt" --upto-line 120   # every map of a test run
python -m csr.lock --list
python -m csr.lock --unlock 1289                                     # room FILE number
```

Lock only after building and testing: the snapshot is what the current
rules and patches make for that room. The note (`--why`) is kept in
`csr/locked.json`, which is shared through git.

When a later scene needs a change in a room that is already locked (the
same room is used again later in the story), don't unlock it. **Amend** it:

```
python -m csr.lock --amend 602 059E 0626 0903
```

Only the listed patches (room file, then hex offsets) come from the current
build; every other patch in that room stays exactly as tested. Relocking an
amended room snapshots the merged result. Every build writes
`build/LOCKED-DRIFT.txt`: locked rooms whose current rules would now differ
(not applied, just listed) and every amendment.

Every build also writes `build/TRIGGER-WALKS.txt`: patches that drop the
party's walk-in at the start of a trigger scene (see the walk-in rule in
PATCHING-GUIDE.md). Keep it empty unless a room is a deliberate exception.
