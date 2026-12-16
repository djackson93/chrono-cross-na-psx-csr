# The bridge: driving BizHawk from scripts

`lua/cc_bridge.lua` lets a program (or an AI assistant) drive the game
through plain files: load savestates, press buttons, take screenshots, read
and write RAM. It made the hard scenes possible: compare the original and
the patched game frame by frame without a person replaying the scene each
time.

## Setup

1. Put `lua/cc_csr.lua`, `lua/cc_bridge.lua` and `build/cc_csr_table.lua`
   in one folder (here `D:\Chrono Cross Stuff\Lua\`) and make a `bridge`
   folder inside it.
2. Set the folder at the top of both scripts (`LUA_DIR` in `cc_csr.lua`,
   `DIR` and `LUA_DIR` in `cc_bridge.lua`).
3. In BizHawk 1.12.1: Tools > Lua Console, open **both** scripts.

Files in `bridge\`:

| File | Who writes it | What |
|---|---|---|
| `cmd.txt` | you / the tool | a command list; first line `id N`. A new id runs once, top to bottom |
| `results.txt` | bridge | appended: one line per command, with the frame number |
| `status.txt` | bridge | rewritten every second: frame, map, story counter, control word, music volume, every actor's script position and X/Z |
| `*.png`, `*.State` | bridge | screenshots and savestates made by commands |
| `reload_table.flag` | bridge (`reload_csr`) | tells `cc_csr.lua` to re-read the table |

**Always use a new id.** A command file with an id that already ran is
ignored (this cost a whole test round once).

## Commands

| Command | Does |
|---|---|
| `load N` | load quick-save slot N (BizHawk slot 0-9) |
| `loadfile NAME` / `savefile NAME` | load / save `bridge\NAME` |
| `hold BTN[+BTN] F` | hold buttons F frames (Up Down Left Right Cross Circle Square Triangle Start Select L1 R1 L2 R2) |
| `tap BTN` | press 3 frames, release 8 |
| `mash BTN F` | tap repeatedly for F frames |
| `wait F` | wait F frames |
| `until_map M F` | wait until MAP_ID = M (at most F frames) |
| `until_pc E PC F` | wait until actor E's script position = PC (hex) |
| `until_free F` / `mash_until_free BTN F` | wait (mashing) until the player has control; unreliable during fades |
| `until_log TEXT F` | wait until the CSR log gets a matching line |
| `shot NAME` | screenshot `bridge\NAME.png` |
| `peek ADDR LEN` / `poke ADDR HEX` | read / write RAM (ADDR like `800E57A0`) |
| `status` | write a status snapshot into results |
| `reload_csr` | make `cc_csr.lua` reload `cc_csr_table.lua` |
| `speed N` | emulation speed percent |
| `note TEXT` | write a marker line |

A command that times out writes `TIMEOUT` and skips the rest of the list.

## Recipes

**Test a patch from a savestate taken inside the room** (the state holds the
old script; `bridge_poke` writes the new one into RAM after loading):

```
python -m csr.bridge_poke --disc1 disc1.bin --state "path/to/QuickSave4.State" \
    --slot 4 --id 60 --out "D:/Chrono Cross Stuff/Lua/bridge/cmd.txt" <<'EOF'
tap Cross
wait 60
shot a1
status
EOF
```

Same with `--orig` to watch the original scene from the same state. If the
room is still loading when the pokes land, `cc_csr.lua` may patch it again
("LATE" in its log): check with a `peek` of a patched offset.

**See the original without poking**: build a table with the room in
`OFF_ROOMS`, copy it over, `reload_csr`, play, then put the real table back.

**Snapshot all global variables** at a point:

```
until_map 220 9000
wait 300
peek 800E57A0 2048
```

Diff two of these:

```python
L = [l for l in open('results.txt') if 'peek 800E57A0' in l]
a, b = (bytes.fromhex(l.split()[3]) for l in L[-2:])
for i in range(0, len(a), 2):
    x, y = (int.from_bytes(v[i:i+2], 'little') for v in (a, b))
    if x != y: print('var %04X: %04X -> %04X' % (i, x, y))
```

**Read one character's whole actor block**: actor array pointer at
`0x800E257C` (read it from a savestate: `Core.bin` byte 6 = RAM), entity E
is at `pointer + E × 0x278`; `peek` 632 bytes and diff as above.

**Watch where a value changes**: repeat `wait 30` / `peek ADDR 2` / `status`
(or `until_map M` between peeks) and look for the first line that differs.

**Get out of a battle** at a savestate taken in one: `mash Cross 300` clears
the results screen (field variables read 0 during battles).

## Keeping it cheap (for AI-driven sessions)

- Prefer `status`, `peek` and diffs over screenshots; take screenshots only
  to confirm what something looks like, and tile several into one image.
- Batch many commands into one id instead of one id per step.
- Decompile only the range you need.
