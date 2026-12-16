# Scene editor

A small program for looking at and patching the game's scenes without
writing hex by hand. It runs on your own computer and opens in your browser.

## Start it

Needs Python 3.9+ (nothing else to install). From the repository folder:

```
python -m csr.editor --disc1 "D:\path\to\Chrono Cross (Disc 1).bin" --lua-dir "D:\Chrono Cross Stuff\Lua"
```

(On Windows `py -m csr.editor ...` works too.) Your browser opens
`http://127.0.0.1:8765`. The paths are remembered, so next time
`python -m csr.editor` is enough. `--lua-dir` is optional: it's the folder
with `cc_csr.lua`, `cc_bridge.lua` and the `bridge` folder (see
[TESTING.md](TESTING.md) and [BRIDGE.md](BRIDGE.md)). Without it you can still
browse and edit; you copy the built table yourself.

The editor only listens on your own computer. It never writes to your disc
image.

## The screen

- **Top**: type a map number (or a room name you gave it) to open a room.
- **Left**: the room's characters ("entities") and their scripts:
  INIT (room loads), UPDATE (every frame), TALK (you press X on them),
  TOUCH (you walk into them), and numbered scripts other scripts start.
  Tags: `party` (a party member slot), `object` (machinery: left as original).
- **Middle**: every instruction. Dialogue is shown in italics. Markers:

| Marker | Means |
|---|---|
| ~~struck-through~~ + `text removed` | the CSR removes this text box |
| `auto skip` (blue bar) | inside a skip the generator made |
| `hand` (orange bar) | inside a patch in `csr/hand_patches.py` |
| `yours` (purple bar) | inside a patch you made in the editor |
| `movie` | an FMV the CSR skips |
| `machinery` (green bar) | an object animation; the CSR leaves it as original |
| `lasting` (yellow) | this changes something that lasts: story, flags, items, party, music, visibility… |
| `unknown` (red) | nobody has worked out this opcode yet |

- **Right**: details for what you clicked. Click one instruction, or
  shift-click a second one to select a range.

## Making a change

1. Select the instructions.
2. Pick an action:
   - **Skip these**: the selection is jumped over (NOPs, then a JUMP to the
     instruction after it).
   - **Remove (NOP)**: replaced with do-nothing bytes.
   - **Walk → teleport**: select a walk (`WALK_TO`) and its `WAIT_FOR_WALK`;
     the character is placed where the walk ends. Remember this only moves
     the character whose script it is (see the patching guide).
   - **Edit bytes…**: type the new bytes yourself (must be the same length).
3. Read the warnings. The editor lists every lasting instruction inside the
   selection, any machinery it would stop, and jumps from elsewhere that
   land inside it. A warning doesn't mean "don't", it means "make sure the
   scene still does this somewhere" (see
   [PATCHING-GUIDE.md §4](PATCHING-GUIDE.md#4-things-that-break-when-you-skip-and-the-fix-for-each)).
4. Write a short note and **Save patch**. It goes into
   `csr/editor_patches.json`; the build merges it with `hand_patches.py`
   (an editor patch at the same offset replaces the hand patch).
5. **Build & send** rebuilds the table, copies it to your Lua folder and
   tells BizHawk to reload it. Re-enter the room to see the change (a
   savestate made inside the room keeps the old script).

Other buttons: turn an automatic skip off (it goes into the editor's
`disabled` list), leave a character completely untouched, turn the CSR off
for the whole room, give the room a name for the list.

## Room picture

The room overview has a **Room picture**: stand in the room in BizHawk (with
`cc_bridge.lua` running and the Lua folder set) and press **Capture from
BizHawk**. The editor checks that BizHawk is really in that map, takes a
screenshot and keeps it as the room's picture (in `csr/editor/room_pics/`,
not shared in git). Recapture any time, e.g. from a better camera angle.
Click the picture for full size; a small copy stays visible while you work
on a selection.

(Drawing backgrounds straight from the disc, without BizHawk, needs the
background image format worked out first; see KNOWN-ISSUES.)

## BizHawk panel

With `cc_csr.lua` and `cc_bridge.lua` running in BizHawk, the **BizHawk**
button shows the bridge status and lets you load a savestate slot, press
X/O, take a screenshot, reload the table, or send any bridge commands
([BRIDGE.md](BRIDGE.md)).

## Unknowns

The **Unknowns** button lists opcodes nobody has worked out yet, by how
often the game uses them. Clicking one (or **Share a finding** on any
instruction) opens a short form that becomes a GitHub issue or text you can
paste anywhere. See [CONTRIBUTING-FINDINGS.md](CONTRIBUTING-FINDINGS.md).

## Sharing your patches

Your names and patches are saved only on your computer, in
`csr/editor_patches.json`. When that file has changes that are not on GitHub
yet, the top bar shows **"You have local changes not yet pushed"** and an
**Open PR on GitHub** button (it copies the file and opens it on GitHub so
you can propose it as a pull request). Full steps, including making your own
branch: [COLLABORATING.md](COLLABORATING.md).
