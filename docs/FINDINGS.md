# Findings reference

Everything here was found on **Chrono Cross (USA) disc 1** (SLUS-01041),
image SHA-1 `91ce7726d264111c068a0bee89784f6ebd42ac54`. Addresses are PS1
RAM addresses. "Verified" means checked against the running game or its
code, not just taken from earlier documentation.

## RAM

| Address | What |
|---|---|
| `0x800E14B8` | pointer to the current room's bytecode start (script "base") |
| `0x800E18D0` | main opcode handler table (256 × 4 bytes) |
| `0x800E16B8` | handler table for `FE xx` opcodes |
| `0x800CED44` | interpreter loop: runs opcodes back to back until one yields or a per-frame budget runs out |
| `0x800E257C` / `0x800E2578` | actor array pointer / actor count; 0x278 bytes per actor |
| actor + `0x228` | that actor's script position (offset from the script base) |
| actor + `0x38` bit 0 | set on the player-controlled actor |
| actor + `0x3C` / `0x44` | X / Z position (32-bit, 16.16 fixed point) |
| `0x1F800004` | (scratchpad) actor whose script is running right now |
| `0x800E57A0` | script variables; `var[n]` is the halfword at `0x800E57A0 + n` |
| `0x800E57A0` (`var[0]`) | **SCENARIO_FLAG**, the main story counter (112 before Radius, 116 after, 124 at Norris) |
| `0x800E57A6` (`var[6]`) | MAP_ID |
| `0x800E411C` | field flags; **bit 0x2 = player can't move** (set by text boxes and cutscenes) |
| `0x800C540C` | player-control routine; `0x800C5530` is the branch that skips movement when bit 0x2 is set (patching it to `00000000` lets Serge move during dialogue; research only) |
| `0x8007EA2E` | held buttons (Up 0x1000, Right 0x2000, Down 0x4000, Left 0x8000) |
| `0x8001249C` | `ClearOTagR` (PsyQ graphics library), not an actor routine |
| `0x80033654` | 'sszl' decompressor |
| `0x800E41B8` | pointer to the current room's message (text) section |
| `0x8008AC45` | music volume (127 = full); the room's own music may also vary it |
| actor + `0x228` / `0x218` | script position / return stack |
| actor + `0xFA` | rotation (4096 units) |
| actor + `0x1B8`, `0x23C` | two colour (RGB) sets, written by `A1` and the `FE45` effect; `0x234` effect progress |
| actor + `0x00`–`0x13` | draw/state flags (Lynx's invisible-vs-visible difference showed here) |

Global variables seen so far:

| var | meaning |
|---|---|
| `0x0000` | SCENARIO_FLAG (story counter): 48 after Marcy, 52 after the fall into the sea |
| `0x0002` | entrance number used to enter the current room |
| `0x0006` | MAP_ID; `0x0008` previous map |
| `0x0018` | answer of a number box; `0x0004` answer of a choice box |
| `0x0032` | battle result (0 win, 2 = the other outcome scripts check) |
| `0x0038`, `0x003A`, `0x0188` | set by the engine/rooms on room loads (not story flags) |
| `0x0106` | story bits (bit 0 set in map 162 after Lynx) |
| `0x0108` | disguise bits (Viper Manor) |
| `0x0310`+ | probably flag bits: bit n in byte `n >> 3` of the variable area (`71` set, `72` clear, `73` test; not fully verified) |

Variable ranges: `0x0000`–`0x03FF` global (saved), `0x0400` and up room
variables (reset when a room loads), `0x0018`–`0x0022` scratch.

In a BizHawk Octoshock `.State` (a zip), main RAM is at byte 6 of `Core.bin`.

## Disc layout

- Sectors are Mode 2 Form 1 (2352 bytes, 2048 data).
- ISO 9660 shows only `SYSTEM.CNF` and `SLUS_010.41`. All other files are
  found through the game's own table in sectors 24–35: 4-byte entries,
  bits 0–22 start sector, bit 23 "dummy". A file ends where the next real
  entry starts. 6,060 entries on disc 1.
- Room archive: `u32 count, u32 offsets[count + 1]`, then subfiles. Subfile 3
  is the field script, 'sszl'-compressed. Normal rooms: `file = 368 + 3 × MAP_ID`
  (verified: file 455 = map 29, file 893 = map 175).
- 'sszl': `"sszl"`, u32 decompressed size, 4 bytes the game doesn't read,
  then an MSB-first bitstream: `1` + 8-bit literal, or `0` + 12-bit ring
  position (0 = end) + 4-bit length (+2). 4 KB ring, write position starts at 1.

## Room script format

`0x80` header, `u32` entity count N, N tables of 32 `u16` script pointers,
bytecode. Pointers and jump targets are offsets from the bytecode start. In
RAM the same bytes sit just before the script base, minus the 0x80 header
(verified byte for byte: Radius room, 0 differences over 6,012 bytes).

Slots: 0 INIT, 1 UPDATE (every frame), 2 ON_ACTION (talk), 3 ON_COLLISION,
4+ called by other scripts (`07`/`08`/`09 entity, script`). Entities with 8–9
slots are the three party members.

Argument encoding: 16-bit values, bit 15 set = constant, clear = variable index.

## Opcodes worth knowing

Lengths are in `csr/opcodes.json`; argument-dependent ones are in
`csr/script.py`. Corrections to cc_fd that were confirmed in the game:

| Opcode | Finding |
|---|---|
| `44` | 3 bytes (cc_fd: 6). Seen at runtime: `44 00 80`, `44 01 80`. |
| `5D` SET_CAMERA_POSITION | `5D 00` + 7 bytes = set (9 total), `5D 01` = wait (2). cc_fd: always 11. |
| `B2` | `B2 00` 2 bytes, `B2 01` 4 bytes (runtime log). |
| `0C` | true NOP (handler only advances the script position). |
| `7F` WAIT_MOVIE | only waits while a movie is playing (`0x800E5458`). |
| `DC` | writes a "room to go to after the movie" record at `0x800E5760`. |
| `7E`, `D4` | start movie playback (two movie tables). |
| `E0` DIALOG | sets the field flag bit 0x2 (player can't move). |
| `6C` | `SCENARIO_FLAG = value` (`var[0]`, via `0x800B5B98`). |
| `34` | actor display/collision flag (actor-local). |
| `B7` | actor + 0x10E (actor-local). |
| `C5`, `FE 43` | add / tween an entry in the room animation table at `0x800E5638`. |

More opcodes (from scripts + testing; "seen" = behaviour observed in game):

| Opcode | Meaning |
|---|---|
| `25 X X Z Z C0 00 80` / `26 X X Y Y Z Z E0` | teleport self (floor / with height) |
| `30 lo hi` | set rotation; angle = `atan2(-(dz), dx)` in 4096 units (checked: 0x055 computed vs 0x054 in game) |
| `3F`/`40`/`42`/`43 00 …` then `… 01` | walk to a point, then wait for the walk |
| `41 S 80` | movement speed; `3D slot anim 80` walk/run animation |
| `36 on ent` | show/hide entity; `35 on ent` collision/flags |
| `34 01` / `34 00` | actor removed from display/collision / back |
| `C1 … ` / `C0 ent` | load an animation set / release it (must be balanced) |
| `A9 ent anim 80`, `C4 ent` | play animation on another entity, wait for it |
| `82 axis ent value` | scale one axis (0x81 = party slot 1, `FB` = self) |
| `93 01` / `93 00` | knocked-down / standing state (party fall in the Viper lab) |
| `AA axis ent value` | rotate an object on an axis (statues) |
| `5D 00 …` / `5E 00 dur` + `5D 01`/`5E 01` | camera to a point / to an actor, then wait; duration 0 = instant; `5E 01` hands the camera back |
| `84 …` / `85` / `86 00 86 01` | party split into positions / wait for it / regroup; `B2 01 …`/`B2 00` lineup override on/off |
| `88 song 80`, `8A` | play song, wait for it to load; `FE1D frames vol` volume fade; `FE6E`/`FE78` save/restore song; `FE63` before song changes |
| `D9 slot 80 var`, `DA` | set up a character model (disguises) / wait |
| `C9 …` | battle; result in `var[0032]` |
| `FE4A ch`, `FE5B` | naming screen, party screen; `96` add to roster, `7B` add to party, `7D`/`97` remove |
| `FE45 on ent mode` + `A1 ent R G B` | colour effect on an entity (Lynx fades in this way) |
| `FE31 ent` / `FE32` | look at an entity / stop looking |
| `A8 01 n 80` / `A8 00 n 80` | fade out / in over n frames |
| `5A room 80 ent 80` | go to room (map) with entrance |
| `E1 n` | choice box (n options); `E4` a choice variant |

Message (text) format: table of 8-byte entries, the first u16 offset is the
table size (so the count). `00` end, `01` new line, `02` new page; codes
with one argument byte: `04 05 08 12 18`; `10` + digits = number input;
`0B` = print a value; `75 75 75` = option line prefix; lowercase `a` = `0x4C`,
digits `0x28`–`0x31`. E1 option line numbers count from the last page.

Handlers checked for the safe-to-skip lists (what they write):

- actor-local only: `93 A5 D6 5B 84 28 A1 2A FE07 FE2D FE0E FE47`
- scratchpad only: `47`; no writes: `FE5A FE19`; sound calls only: `9B 9C D3`
- lighting/colour: `C2` (actor colour and room colour at `0x800E0010`)
- interpreter yield: `59 CA`
- kept (write variables, global field state, control flags or the actor
  table): `71 48 FE6E FE04 FE11 FE14 FE2B FE21 FE63 FE45 FE49 FE22 E4`

## Movies on disc 1

40 movie instructions in 21 rooms. 11 are `DC + movie` (become a room
change), the rest are removed. The opening sequence is map 8 (file 392): it
names Serge, adds Serge, Kid and a random third member, plays the opening
movie and goes to room 22.

## Curiosities

- Map 22 (file 434), entity 15 contains a leftover **debug room-select menu**
  (a choice box that sets the next room from a variable).
