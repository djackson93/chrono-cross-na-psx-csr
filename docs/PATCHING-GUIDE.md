# Patching guide: shortening a scene, start to finish

This is the method used for every hand-made scene in this project. It is
written so that someone who has never seen the project can pick up any room
of the game and patch it the same way, with nothing but this repository,
Python 3.9+, BizHawk 1.12.1 and their own disc image.

Read [HOW-PATCHES-WORK.md](HOW-PATCHES-WORK.md) first for the automatic
parts (text removal, generated skips, movies). This guide is about the part
that needs a person: scenes the generator can't shorten well on its own.

Contents:

1. [The goal and the rules](#1-the-goal-and-the-rules)
2. [Tools and setup](#2-tools-and-setup)
3. [The method, step by step](#3-the-method-step-by-step)
4. [Things that break when you skip, and the fix for each](#4-things-that-break-when-you-skip-and-the-fix-for-each)
5. [Writing the patch bytes](#5-writing-the-patch-bytes)
6. [Checking that nothing lasting was lost](#6-checking-that-nothing-lasting-was-lost)
7. [Worked examples](#7-worked-examples)

---

## 1. The goal and the rules

The CSR makes the game play **exactly like the original, minus cutscenes and
dialogue**. Nothing about battles, enemies, items, stats or the route may
change. In practice:

| Keep (as the original) | Remove |
|---|---|
| every choice box (you still choose) | plain text boxes and NPC talk |
| naming and party screens (recruitment) | character walks, turns, animations, poses |
| item/money boxes that tell you what you got (only next to the give) | waits, camera pans, scene-only music changes |
| battles, story flags, party/roster changes, items | FMVs |
| **machinery**: doors, elevators, stairs, ladders, pillars, statues, cage bars, anything that isn't a character | |
| text boxes speedrun tricks depend on (e.g. Viper Manor "Guard Skip") | |
| walk-into prompts outside scenes, number-entry and value boxes (codes, dials) | |
| the final music of a scene | |

Rules of thumb that came out of testing:

- **Start the scene visibly, then jump to its end.** The player should see
  that something started (a fade, someone appears), then land on the
  result. "Put everyone where the scene ends, then start the fight" is the
  usual shape.
- **Characters end where the original leaves them**, facing the same way.
  A skipped walk becomes a teleport to where the walk ends.
- **Every lasting change still happens**: flags, story counter, party,
  items, music, character models (disguises), visibility, effect state.
- **Leave machinery alone.** The generator does this automatically (see
  [HOW-PATCHES-WORK.md](HOW-PATCHES-WORK.md#mechanism-rule)); do the same by
  hand.
- When unsure whether something matters, compare against the original in
  the emulator (section 6) rather than guessing.
- **The speedrun route must work fully; every other choice must at least
  never softlock** and should behave like the original (for example Macha
  still walks off if you don't recruit her, because that is the time a
  runner would lose).
- **Trigger walk-ins stay.** When the party walks into a trigger, slot 1
  runs to the spot and slots 2 and 3 walk into their starting places (a
  `PARTY_SPLIT` `84` + its wait `85`, or their own walk scripts run by the
  scene). Runners save time by bringing slots 2/3 close before touching the
  trigger, so that walk-in is kept: do it right and the scene starts
  sooner, do it wrong and it doesn't. The generator already never skips a
  character's walk or a party split; hand patches must keep them too. Every
  build lists patches that break this in `build/TRIGGER-WALKS.txt` (a scene
  counts as trigger-started when it begins in an entity's script 3; its
  "start" is everything before its first text box, choice or battle).
  Walks later in a scene, and scenes that start on entering a room, can
  still be shortened.
- **If a skip leaves nothing visible** (the player can't tell anything
  happened), add a short fade, case by case (key `fade` in
  `editor_patches.json`, see [MANUAL-EDITS.md](MANUAL-EDITS.md)). A fade can
  run during a walk that is kept, so it costs no time.
- **Keep the scene's own reaction where it removes a jarring cut**: e.g.
  Polly dropping onto the deck before her fight, the skeleton bursting in
  after a short pause. Ask the runner when in doubt.

## 2. Tools and setup

| Tool | What for |
|---|---|
| `Scene Editor.bat` (double-click) | the scene editor: read any room with labels and dialogue, make and save patches, build & send to BizHawk ([EDITOR.md](EDITOR.md)) |
| `python -m csr.decompile --disc1 disc1.bin --file N --range A-B` | read a room's script (`N` = room file, `A-B` hex offsets) |
| `python -m csr.build --disc1 disc1.bin --out build --no-disc` | rebuild the Lua table + `event_skips.csv` (seconds) |
| `lua/cc_csr.lua` in BizHawk | applies the table live, logs text that got through |
| `lua/cc_bridge.lua` in BizHawk | lets a script drive the game: load states, press buttons, screenshot, read/write RAM ([BRIDGE.md](BRIDGE.md)) |
| `python -m csr.bridge_poke ...` | write a bridge command file that loads a savestate and puts the patched (or original) script into RAM |
| `python -m csr.state_ram x.State ram.bin` | dump RAM from a savestate |

Room numbers: `room file = 368 + 3 × MAP_ID`. The overlay of `cc_csr.lua`
shows both (`file 878 / map 170`).

Ask the person testing for **savestates** at three moments: just before the
scene's trigger, in the middle of anything that looks wrong, and right after
the scene. They are the cheapest way to iterate.

## 3. The method, step by step

### Step 1 - find the scene's script

1. Load the room in BizHawk with `cc_csr.lua` running; note `file / map`.
2. List the room's characters and their scripts:
   ```
   python -m csr.decompile --disc1 disc1.bin --file 863
   ```
   Each character (entity) has up to 32 script slots: **0** INIT (room load),
   **1** UPDATE (every frame), **2** ON_ACTION (you press X on them),
   **3** ON_COLLISION (you walk into them), **4+** called by other scripts
   with `07`/`08`/`09 entity script` (async / unknown / blocking).
3. The scene is usually slot 2 or 3 of an invisible "trigger" entity, or a
   CALLed subroutine. A long run of `E3 … E2` (character lines) between
   `2C` (controls off) and `2B` (controls on) is the scene.
4. Check `build/event_skips.csv` for what the generator already does there.

### Step 2 - write down the scene's timeline

Decompile the whole scene, then list for yourself, in order:

- every **RUN** (`07`/`09 entity, script`) and what that script does (walk,
  animation, fade, effect…); decompile those too;
- every **state change**: `6C` story counter, `10`–`21` writes to variables
  below `0x0400`, `71`/`72` flag bits, items (`BB`/`BD`), party (`7B`, `7D`,
  `96`, `97`, `B2`, `84`–`86`), models (`D9`), battle (`C9`), room change
  (`5A`), naming/party screens (`FE4A`, `FE5B`), music (`88`, `FE1D`, `8A`);
- **branches**: `94` "character in party", `02` IF on a variable, `69`–`6B`
  on the story counter, `E1` choice answers. Every branch needs its own
  patch (e.g. "Kid in the party" and "Kid not in the party" versions).
- where each character **ends up**: the last walk (`42`/`43`/`3F`/`40`),
  last teleport (`25`/`26`) and last rotation (`30`) of each one.

### Step 3 - decide the new timeline

Typically:

```
trigger (unchanged) → keep 2C → [anything visible that "starts" it]
  → lasting state changes, in the original order
  → each character placed at its end spot (teleport + facing)
  → final effect/visibility/music state
  → whatever comes next (battle, choice, room change, 2B controls on)
```

### Step 4 - write the patch

See section 5. Save it from the editor, or add it to the `hand` list of
`csr/editor_patches.json` under the room's file number with a note saying
what it does (older patches live in `csr/hand_patches.py`; both work the
same). If it overlaps an automatic skip, turn that skip off (`disabled`).
Rebuild with `--no-disc`.

If the room is **locked**, amend it instead of unlocking
([TESTING.md](TESTING.md#locking-tested-rooms)) so its other, already tested
patches can't change.

### Step 5 - test with the bridge

```
python -m csr.bridge_poke --disc1 disc1.bin --state slot.State --slot 4 \
    --id 60 --out "D:/.../bridge/cmd.txt" <<'EOF'
tap Cross
wait 60
shot a1
wait 90
shot a2
status
EOF
```

Look at the screenshots and the `status` line (map, story counter, every
character's script position and X/Z). Compare with the same commands run
with `--orig` (section 6). When it looks right, copy `build/cc_csr_table.lua`
into the Lua folder, send `reload_csr`, and have the tester play it from a
savestate **taken before entering the room** (a savestate made inside the
room keeps the old patched script in its RAM; the overlay warns
`** OLD CSR PATCHES IN THIS SAVESTATE **`).

### Step 6 - lock it and write it down

When the runner approves it, lock the room
([TESTING.md](TESTING.md#locking-tested-rooms)). Add it to
[PROGRESS.md](PROGRESS.md) and anything new you learned to section 4 below
or to [FINDINGS.md](FINDINGS.md).

## 4. Things that break when you skip, and the fix for each

Every item here was a real bug in this project. Check the whole list for
every scene.

| Symptom | Cause | Fix |
|---|---|---|
| Softlock right after a removed text box | a script waits in a loop on `var[0022]`, which the game only moves while a text box is open | the generator removes such loops when the text is gone; if the text was opened by **another** character's script, cut the loop by hand. (In a few rooms `var[0022]` is also used as a plain flag; leave those alone.) |
| Scene freezes after hiding a character | `36 00 FB` (hide self) or hiding the entity that is running the scene stops its own script | to take a character away, run `34 01` inside its own script; never hide the director |
| A skip costs seconds instead of saving them | a long run of `0C` NOPs: the game runs only a few instructions per frame | put the `01` JUMP first, NOPs after (the build does this for hand patches) |
| A text box still shows (or flashes) | something sits between the `E0`/`E3` and its `E2` (a turn, an animation, another script), so the automatic rule left it | NOP just the `E0` and the `E2`, keep the rest |
| Off-route answer softlocks or does nothing | the cut jumped over the branch for the other answer | keep every answer's branch, or copy the original bytes for it (map 78 has an example) |
| Game resets to the title screen at a party screen later | a skipped `C1` (load animation) without its `C0` (release) left an animation slot in use | replay `C0 entity` for every animation released in the skipped part (the generator does this: key `animrel`) |
| Music silent after the scene, or stays quiet | skipped `FE1D` (volume fade) or the `8A` wait for a song to load | replay the last `FE1D` (key `musvol`); never skip `8A` |
| Characters invisible after the scene | the visibility replay kept only the last `36` per flag value, not per character | replay the last `36 on/off entity` **per entity** |
| Party lying on the floor | a scene started the party's next script while their "fall" script (ends with `93 00` stand-up) was still running; starting a new script on a character stops the old one | keep the original wait before the next script (Viper lab, `DISABLED 878: {0x045B}`) |
| Guards walk instead of run | their setup script (speed `41 14`, run anim `3D 01 02`) was interrupted by their run script | shorten the setup script and wait for it before starting the run |
| Character never visible (Lynx) | he starts transparent; an effect script fades his colour in (`FE45` + `A1` loop) | run the original fade-in script (`09 0D 25`) or set the exact end state; compare actor RAM (actor + 0x1B8, + 0x234, + 0x23C) with the original |
| Elevator/stairs pop instead of moving | an object's script was shortened | machinery rule: never shorten object scripts (`DISABLED`, or the generator's object rule) |
| Statue turns too fast, wall opens instantly | waits between rotation / background-frame steps were cut | machinery rule (mechanism ranges) |
| Elevator doesn't come down at all | a hand patch overwrote the bytes that started the elevator script | when a hand patch replaces a range, re-issue every `07`/`09 RUN` in it that something lasting depends on |
| Choice is ignored ("Refuse" acts like "Accept") | a skip jumped past the code that reads the answer | branch-stability rule: every jump inside a skipped range must land inside it (the generator loops until stable) |
| Black screen / freeze on the next room | a skip left the room the same frame the trigger fired, before a disc/sound wait | keep a short visible part (a walk or the original few frames) before the room change |
| Reset after a party screen | a shortened character script ended on padding instead of an end instruction; the party screen reloads scripts and resumes each character where it rests | end every shortened script on the original end instruction at its original position, NOPs (`0C`) in between (the build does this: `rest_at_original_end`) |
| Camera stuck / player can't move | skipped the camera hand-back (`5E 01`) or the controls-on (`2B`) | `5E 01` and `2B` are never skipped; make camera moves instant (`5D`/`5E` with duration 0) instead of removing them |
| Party doesn't regroup / walks oddly | skipped `86 00`/`86 01` (regroup) or `B2` (lineup override) | keep `84` split / `85` wait / `86` regroup and every `B2` |
| Character overlaps another one | the original moved the party aside first (party split `84`) | keep the split that clears the spot |
| Wrong direction after a teleport | a walk sets facing on the way | add `30 lo hi` (rotation); angle = `atan2(-(dz), dx)` in 4096 units |
| Disguises/models wrong | `D9` model setup and the flag next to it (`16 08 01 …`) skipped | keep model setups and their flag |
| Text from the trimmed choice comes back | choice messages are trimmed in RAM by the Lua (`TRIM_CHOICES`) | don't remove choice boxes; they are trimmed to the question automatically |
| Number box / code missing | the box with digits (`10` + `28`–`31`) or a value (`0B`) was removed | they are kept automatically; check `room_patches` if one goes missing |

**Room-local vs lasting**: variables `0x0400` and up are reset when a room
loads; a scene that ends by leaving the room only needs the lasting part
(variables below `0x0400`, flag bits, party, items, story counter).

**Engine-set values**: some globals change by themselves on room loads
(`0x0038`, `0x003A`, `0x0188`, the previous-map value `0x0008`). Don't copy
them; check in section 6 that they come out the same.

## 5. Writing the patch bytes

### The hand-patch format

```python
HAND = {
    863: [   # room file
        (0x011D, '<original bytes hex>', '<new bytes hex>', 'what this does'),
    ],
}
```

- The new bytes must be **exactly as long** as the original bytes (nothing
  moves, so every jump target stays valid).
- Pad with `0C` (NOP). If the original ends on `00` (STOP) or `0D` (RETURN),
  end on the same byte at the same position.
- If a jump from elsewhere lands inside your range, either keep that spot
  meaningful or check that every source of that jump is also replaced.
- A room listed in `HAND` loses its generated cutscene skips where they
  overlap a hand patch (text and movie skips still apply).
- `DISABLED` turns off single generated patches; `UNTOUCHED` protects whole
  characters; `OFF_ROOMS` turns the CSR off for a room.

### The pieces you use most

| Bytes | Meaning |
|---|---|
| `01 LL HH` | JUMP to `HHLL` |
| `0C` | NOP |
| `25 XX XX ZZ ZZ C0 00 80` | teleport self to X,Z on the floor |
| `26 XX XX YY YY ZZ ZZ E0` | teleport self with height |
| `30 LL HH` (HH ∣ 0x80) | face direction (4096 units, e.g. `30 00 84` = 0x400) |
| `07 EE 2S` / `09 EE 2S` | run entity EE's script S (async / wait for it) |
| `36 01 EE` / `36 00 EE` | show / hide entity EE |
| `2D LL HH` (HH ∣ 0x80) | wait frames (`2D 3C 80` = 60) |
| `A8 01 FF 80` / `A8 00 FF 80` | fade out / fade in over FF frames |
| `88 SS 80` | play song SS (`88 FF 80` = stop) |
| `FE 1D FF 80 VV 80` | music volume to VV over FF frames |
| `6C VV 80` | story counter = VV |
| `15 VV VV BB BB 40` | var[VVVV] ∣= BBBB (a constant) |
| `5A RR 80 EE 80` | go to room (map) RR, entrance EE |
| `3B` | stop this script (after `5A`) |
| `5E 00 00 80 5E 01` | camera back to the player, instantly |
| `84 …` `85` `86 00 86 01` | party split / wait for it / regroup |
| `C0 EE` | release entity EE's loaded animation |

A teleport only affects the character running the script. To place
character E, change **E's own** walk script (the one the scene runs with
`07/09 E script`) into a teleport, and keep the RUN in the scene.

## 6. Checking that nothing lasting was lost

Do this for every scene that skips more than a room's worth of code (and
always when the skip leaves a room early or jumps across rooms).

1. **Original run**: build a table with the room off (`OFF_ROOMS`) or use
   `bridge_poke --orig`, load the "before" savestate, play to a fixed point
   after the scene, `peek 800E57A0 2048` (all global variables and flag bits).
2. **Patched run**: the same, with your patch.
3. Diff the two peeks halfword by halfword (snippet in [BRIDGE.md](BRIDGE.md)).
4. Every difference must be explained: room-local (≥ `0x0400`), scratch
   (`0x0018`–`0x0030`), engine-set (`0x0008`, `0x0038`, `0x003A`, `0x0188`),
   or something your patch must set.
5. Compare at the **same moment** (e.g. 300 frames after the target room
   loads). Values a room sets on arrival look like differences otherwise.
6. For a character that looks wrong, `peek` its actor block
   (actor array pointer `0x800E257C`, 0x278 bytes each) in both runs and diff
   it the same way: position (+0x3C/+0x44), script position (+0x228),
   colour (+0x1B8, +0x23C), effect (+0x234), flags (+0x00–0x13).

To find which room or which moment sets a value, peek it after every room
change (`until_map M`) or every 30–60 frames and look where it flips.

## 7. Worked examples

All are in `csr/hand_patches.py` with notes.

**Viper Manor gate, map 142 (file 794).** Trigger → party into position →
"Charge / Think up a plan / Leave" choice → straight into the fight. Jumps
over the talk between each answer and its consequence; the choice box itself
is untouched.

**Lynx and Viper, map 165 (file 863).** The trigger's two scene subroutines
(Kid in party / Kid as an NPC) are rewritten to: make Lynx and Viper
visible, run the bookshelf's own script (machinery, unchanged), run the
party split that clears Lynx's spot, teleport both through their own
shortened walk scripts, run Lynx's fade-in script (he starts transparent),
then the battle song. Found by bridge-diffing Lynx's actor block against the
original.

**After beating Lynx, map 165 → Guldove (map 220).** Five rooms of story
(165, 201, 162, 186, 144) are skipped by going straight to map 220
entrance 4. The global-variable diff (section 6) showed their only lasting
effects were the story counter (52) and `var[0106]` bit 0; both are set
before the `5A`. Saves ~1:52.

**Elevator in map 158.** The guards' fix replaced the bytes that started
the elevator (`09 08 26`); the elevator stopped coming down. Re-adding the
RUN fixed it; then the generator's shortening of the elevator script made it
"pop", so that one generated patch was disabled. This led to the general
machinery rule.
