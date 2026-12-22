# Changing things by hand

New edits go in **`csr/editor_patches.json`** (what the scene editor writes;
you can also edit it by hand). Older hand patches are in
**`csr/hand_patches.py`**; both are merged by the build and mean the same
thing. An entry in `editor_patches.json` at the same offset replaces the one
in `hand_patches.py`.

## editor_patches.json at a glance

Offsets are hex strings, room files are strings:

```json
{
 "hand":      {"1289": [["09A3", "<original bytes>", "<new bytes>", "what it does"]]},
 "disabled":  {"1289": ["09B8"]},
 "untouched": {"1157": [9, 11]},
 "off_rooms": [818],
 "fade":      {"1040": {"070B": "out", "0729": "in"}},
 "room_names":{"1028": "Korcha's House (Guldove - Another World)"}
}
```

| Key | Means |
|---|---|
| `hand` | your patch: the bytes at that offset are replaced (same length). The original bytes are checked, so a patch never lands on the wrong data. If the new bytes are NOPs followed by a jump to the end, the build moves the jump first. |
| `disabled` | turn one automatic patch off (its `skip_from` in `build/event_skips.csv`, a text box's offset or a movie's offset). Turn off any automatic skip your hand patch overlaps. |
| `untouched` | these characters (entity numbers) keep their scripts and text exactly as the original. |
| `off_rooms` | the CSR does nothing in this room. |
| `fade` | add a short fade to a generated skip at that offset: `"out"` (fade to black as it starts), `"in"` (fade back in at the end), `"both"` (a list of offsets means both). For skips that would otherwise show nothing. |
| `room_names` | names for the editor's room list. |

Locked rooms ignore all of this until they are unlocked or amended
(`python -m csr.lock --amend FILE OFFSET...`, see TESTING.md).

After editing, rebuild:

```
python -m csr.build --disc1 "Chrono Cross (Disc 1).bin" --out build --no-disc   # Lua table only, for testing
python -m csr.build --disc1 "Chrono Cross (Disc 1).bin" --out build             # everything
```

Then copy `build/cc_csr_table.lua` next to `lua/cc_csr.lua` and send the
bridge `reload_csr` to test in BizHawk (the editor's **Build & send** does
both; see TESTING.md).

## Words used below

- **Room file**: the game's file number for a room archive. For normal rooms
  `file = 368 + 3 × MAP_ID`. The CSR Lua overlay shows both (`file 455 / map 29`).
- **Offset**: position in the room's bytecode, in hex. The decompiler, the
  CSV, the Lua log and `hand_patches.py` all use the same numbers.

## Looking at a room's script

```
python -m csr.decompile --disc1 disc1.bin --map 29                  # list scripts per character
python -m csr.decompile --disc1 disc1.bin --map 29 --range 0471-0650
```

Each line is `offset: bytes  meaning`. Script slots per character: 0 INIT
(room load), 1 UPDATE (every frame), 2 ON_ACTION (you press X on them),
3 ON_COLLISION (you walk into them), others are called by other scripts.

From a savestate (shows the bytes as they are in memory, patched or not):

```
python -m csr.state_ram mystate.State ram.bin
python -m csr.decompile --ram ram.bin --range 0200-0300
```

## Turning off one skip

Find the room file and the patch's offset (`skip_from` in
`event_skips.csv`, the offset of a text box in the decompiler, or the offset
of a movie), then add it to `disabled` in `editor_patches.json` (or the
editor's "turn this skip off" button), or to `DISABLED` in
`hand_patches.py`:

```python
DISABLED = {
    434: {0x0218},          # map 22: keep the elevator arrival as it was
}
```

## Writing your own skip

Use this when the generated skips for an event aren't good enough (for
example, you want to jump over a room change). A hand patch replaces the
generated cutscene skips for that whole room; text and movie skips still
apply.

1. Decompile the event and find:
   - where it starts (after `2C DISABLE_CHARACTER_CONTROLS`),
   - every instruction that changes state (flags, items, party, battles,
     `SCENARIO_FLAG`, room changes),
   - the music it ends on (last `88 PLAY_SONG` the player would hear).
2. Pick places to jump *from* (any instruction start you can overwrite with
   3 bytes) and *to* (an instruction start that the original would also
   reach). Jump: `01 LL HH` = `JUMP HHLL`.
3. Check that what you jump over changes no state, including scripts it
   calls (`05`) and character scripts it starts (`07`/`08`/`09`).
4. Add it with the original bytes it overwrites (in `editor_patches.json`
   `hand`, or in `hand_patches.py` like this):

```python
HAND = {
    455: [
        (0x047F, '2c3301', '014605', 'Radius: talk -> battle'),
        ...
    ],
}
```

### Worked example: Radius (map 29, file 455)

The event is entity 5's ON_ACTION script (Serge's mom):

```
047A  if 112 != SCENARIO_FLAG jump 064B     only runs at the right story point
047F  DISABLE_CHARACTER_CONTROLS ...        mom's dialogue
0513  SET_NEXT_ROOM(49) STOP                flashback room, then Radius walks in
0546  var[040C] = true / C9 / FE 10         battle setup and battle
0553  IF battle result ...
0570  PLAY_SONG(255) ...                    post-fight scene
05CA  ADD_CHARACTER_TO_PARTY(16)            Radius joins
05CE  RENAME / party screen / dialogue
05F3  PLAY_SONG(4)                          room music back
05FC  dialogue
0632  SCENARIO_FLAG = 116
```

Patches: `047F → JUMP 0546` (straight to the battle), `0570 → JUMP 05CA`,
`05CE → JUMP 05F3` (keep the room music; jumping straight to 0632 left the
battle music playing), `05FC → JUMP 0632`.

### Worked example: Norris (map 175, file 893)

Entity 4's room-entry script. The generator reproduced the hand-made skip on
its own: `0219 → JUMP 0284` (SCENARIO_FLAG = 124, then Norris joins, rename
and party screens), with the last song, fade and background layers replayed
first. It removes about 14.5 seconds of waits plus 7 scene calls. No hand
patch needed.

## Adding a new opcode to the "safe to skip" lists

If many skips end early on the same unknown opcode (see
`stopped_early_because` in the CSV), look at what its handler does:

1. Find its handler: main table at RAM `0x800E18D0` (4 bytes per opcode),
   FE table at `0x800E16B8`.
2. Disassemble it (any MIPS disassembler on a RAM dump).
3. If it only writes the current character's own data (the pointer at
   `0x1F800004`), the scratchpad, or calls sound code, it can go in `SAFE`
   / `SAFE_FE` in `csr/events.py`. If it writes script variables
   (calls `0x800B5B98`), global field state or control flags, it can't.
4. Add a comment saying what it writes, rebuild, test.
