# How the patches work

Every room in Chrono Cross has a **field script**: bytecode the game runs to
place characters, start conversations, play cutscenes and change the story.
All three kinds of patch here edit that bytecode, and only that. They never
move anything: every edit writes the same number of bytes it replaces, so
every jump target in the script stays valid.

The tools apply them in this order, to each room, checking the original
bytes before every write (a patch whose bytes don't match is skipped):

1. hand-made patches (`csr/hand_patches.py`)
2. generated cutscene skips (`csr/events.py`)
3. movie skips
4. text-box removal

## 1. Text boxes

A plain text box is two instructions back to back:

```
E0 mm mm ff      DIALOG(message)            or  E3 ss mm mm ff  CHARACTER_DIALOG
E2               WAIT_DIALOG                    (waits for the player to press X)
```

Both are replaced with `0C` (a one-byte NOP: the game's handler only moves
the script position forward). A **choice box** has `E1` between the text and
the wait, and is never touched.

## 2. Cutscene skips

A cutscene is a script that takes control away from the player
(`2C DISABLE_CHARACTER_CONTROLS`) and later gives it back
(`2B ENABLE_CHARACTER_CONTROLS`). Between those, instructions fall into
three groups (the lists are at the top of `csr/events.py`, each with a note
saying how it was confirmed):

| Group | Examples | Treatment |
|---|---|---|
| **Presentation** | walk, turn, animate, wait, camera, sound effects, text boxes, lighting | can be skipped |
| **Presentation that sticks** | song (`88`), fade (`A8`), background layers (`80`/`81`), visibility (`36`), background animation (`75`) | skipped, but the *last* one of each kind is replayed |
| **State** | anything that writes a variable or flag, `SCENARIO_FLAG`, items, money, party/roster, battles, naming/party screens, room changes, movies, choice boxes, and anything not yet understood | never skipped; a skip ends here |

The generator walks each cutscene and finds stretches made only of
presentation. Each stretch becomes a short block written over its first bytes:

```
[last song] [last fade] [last layer changes] [last visibility changes]  01 KK KK  (JUMP to K)
```

where K is the first instruction after the stretch that changes state. The
rest of the stretch stays in the file but is never reached.

**Safety checks** (a stretch that fails any of them is shortened or dropped):

- Every subroutine it calls (`05 CALL`) and every other character's script it
  starts (`07`/`08`/`09 RUN_ENTITY_SCRIPT`) is followed, recursively, and
  must also be presentation only. That includes the party members' scripts.
- A variable write inside another character's animation script is allowed
  only if it is a room variable (`0x0400` and up, reset when the room loads)
  and no other character's script mentions it. These are things like
  lighting fades.
- Every branch inside the stretch must land inside the stretch.
- No jump anywhere in the room may land in the middle of the new block.
- The block must fit in the stretch.
- Only stretches worth it are skipped: at least 20 frames of waits, 3 text
  boxes, or 2 called scripts.

More rules added after play-testing:

- **Branch stability.** Shortening a stretch can leave an earlier "if"
  pointing outside it (a choice answer was ignored this way). The check is
  repeated until no branch leaves the stretch.
- **Replays per character.** Visibility (`36`) is replayed per entity, the
  last animation release (`C0`) per entity, and the last music volume fade
  (`FE1D`). `8A` (wait for a song to load) is never skipped.
- **Shortened scripts end where the original ends.** A character script
  that was shortened ends with NOPs and then its original end instruction
  at its original position: the party screen reloads the room script and
  resumes every character where it rests.
- **Choice boxes** are trimmed to their last page (the question) in RAM by
  the Lua; the box itself is never removed. Boxes that ask for a number
  (`10` + digits `28`–`31`) or show a value (`0B`) are kept like choices.
- **Walk-into prompts** outside scenes (an `E3` box with no other
  presentation) are kept.
- **Item boxes** are kept: `E0` boxes next to a give, and `E3` boxes whose
  message has the item-name slot (`0E`). A kept box also keeps its `E2`
  and the window reset (`62`) before it.
- **Text-sync loops.** Some scripts wait for a text box to reach a certain
  page with a loop on `var[0022]` (`02 22 00 …` followed by a JUMP back),
  which the game only moves while a box is open. When the box the loop
  waits for was removed (opened by that script, or by a script it ran), the
  loop is removed too, otherwise the scene would freeze. It is left alone if
  any other character sets `var[0022]` itself (then it is a plain flag) or
  if it overlaps another patch.
- **Jump first.** The game runs only a few instructions per frame, so a
  long run of NOPs costs real time. Hand patches written as "NOPs, then a
  JUMP to the end" are turned into "JUMP, then NOPs".
- **Fades on request.** A generated skip listed under `fade` in
  `editor_patches.json` gets a short fade out as it starts, a fade in at
  its end, or both, for scenes where the skip would otherwise show nothing.

### Mechanism rule

Machinery plays exactly as in the original. Two parts:

1. **Object entities**: a character that never speaks, has no dialogue face
   and no character animation (`3C`, `A9`, `C1`, `BF`, `9E`, `E0`/`E3`),
   and either sets its walk animations to "none" (`3D xx 00`) or changes the
   background / rotates (`AA`, `80`, `81`, `75`) is an object (elevator,
   stairs, ladder, cage bars, door). A cutscene skip may not run or shorten
   an object's script.
2. **Object animations in any script**: rotations (`AA`) and background
   frames stepped with waits (`80`/`81` with only `2D`/`C6`/`0C` between)
   form a protected range, from the instruction after the last dialogue wait
   (`E2`) before them to the waits right after the last one. Nothing in
   that range is skipped (code statue, wall opening).

`event_skips.csv` lists every generated skip with the frames it removes and,
if it ended early, why (`stopped_early_because`).

**Known trade-off:** characters don't walk to their end positions and
fades/lighting changes inside skipped character scripts end at their
starting value. Rooms reset all of that when you leave and come back.

## 3. Movies

`7E PLAY_MOVIE` and `D4` (a second movie opcode) switch the game into the
movie player. `7F WAIT_MOVIE` waits only while a movie is playing.

- `DC room param` right before a movie means "after the movie, go to this
  room". `DC + movie + 7F` becomes `5A SET_NEXT_ROOM(room, param)` plus NOPs,
  so you go straight there.
- Any other `movie + 7F` becomes NOPs and the script just continues.

Movies started from somewhere other than a room script (the title screen
intro, battles, the world map) are not covered yet.

## Where the patches end up

- `lua/cc_csr.lua` applies the patches live in BizHawk whenever a room's
  script loads (recognised by a fingerprint of the script, not the map
  number). This is the testing setup.
- `python -m csr.build` applies them to the disc image: each room script is
  decompressed, patched, recompressed (our compressor produces output the
  game's own decompressor accepts, and smaller than the original, so it
  always fits back in place), written back into its archive, and the changed
  sectors get new EDC/ECC. The build then reads every patched room back from
  the new image to check it.
- **Locked rooms** (play-tested, listed in `csr/locked.json`) are built from
  their saved snapshot instead of the current rules, so changing a rule
  can't change a tested scene. `build/LOCKED-DRIFT.txt` lists locked rooms
  the current rules would now patch differently. See
  [TESTING.md](TESTING.md#locking-tested-rooms).
