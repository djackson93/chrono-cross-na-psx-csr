# Scene editor

A small program for looking at and patching the game's scenes without
writing hex by hand. It runs on your own computer and opens in your browser.

## Start it

Needs Python 3.9+ installed (nothing else). **Double-click
`Scene Editor.bat`** in the repository folder. A small window opens (that is
the editor running; close it to stop the editor) and your browser opens
`http://127.0.0.1:8765`. You don't need an IDE or a terminal.

- **First run:** a file picker asks for your original Chrono Cross (USA)
  disc 1 `.bin` (the original, not the CSR one). It is remembered in
  `csr/editor/config.json` (not shared).
- **Lua folder:** open **Settings** (top bar) and enter the folder with
  `cc_csr.lua`, `cc_bridge.lua` and the `bridge` folder, e.g.
  `D:\Chrono Cross Stuff\Lua` (see [TESTING.md](TESTING.md) and
  [BRIDGE.md](BRIDGE.md)). With it set, **Build & send** copies the new table
  there and tells BizHawk to reload it. Without it you can still browse and
  edit; you copy the built table yourself.
- **Dark mode** is in Settings too.

If something goes wrong at start-up, the window stays open with the error.

From a terminal it still works the old way (`py -m csr.editor`, optionally
with `--disc1`, `--lua-dir`, `--port`, `--no-browser`).

The editor only listens on your own computer. It never writes to your disc
image.

## Finding your way

- **Room list**: click the box at the top, then type a map number, a file
  number, a room name or a character's label ("Karsh", "Fargo"). Enter
  opens the first match.
- **The address bar remembers where you are** (`#file=1049&line=028F`):
  refresh, Back/Forward and bookmarks bring you back to the same room and
  line. Paste such a link to someone to show them a line.
- **Labels**: each character can have a label (who it is: "Fargo",
  "Trigger: fog choice"), and each script a short label. Click ✎ next to a
  character. Labels in *italics with a ?* are guesses not checked in game
  yet. Labels are shared with everyone through `csr/labels.json`.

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
   - **Wait length** (click a `WAIT`): type the new length in frames
     (60 = 1 second), press **Use this length**, then save it like any
     other patch.
   - **Edit bytes…**: type the new bytes yourself (must be the same length).
     If your bytes jump to the end of the selection after some NOPs, the
     build moves the jump to the front automatically (the game runs only a
     few instructions per frame, so a long run of NOPs would cost time).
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
`disabled` list), leave a character completely untouched (its text and
scripts stay exactly as the original: used for the key-duty pirates on the
ghost ship), turn the CSR off for the whole room, give the room a name for
the list.

**Locked rooms** (play-tested, see [TESTING.md](TESTING.md#locking-tested-rooms))
are built from their saved snapshot. You can still look at them in the
editor, but a change you save there won't reach the game until the room is
unlocked or amended.

## Room picture

The room overview shows a **Room picture**. For most maps it is the
background drawn straight from your disc (no characters or moving parts;
made the first time you open the room and kept in
`csr/editor/backgrounds/`, not shared). You can also stand in the room in
BizHawk (with `cc_bridge.lua` running and the Lua folder set) and press
**Capture from BizHawk**: the editor checks that BizHawk is really in that
map, takes a screenshot and keeps it (in `csr/editor/room_pics/`, not
shared). When a room has both, a button switches between them. Click the
picture for full size; a small copy stays visible while you work on a
selection.

## BizHawk panel

With `cc_csr.lua` and `cc_bridge.lua` running in BizHawk, the **BizHawk**
button shows the bridge status and lets you load a savestate slot, press
X/O, take a screenshot, reload the table, or send any bridge commands
([BRIDGE.md](BRIDGE.md)).

**What's running?** Pause BizHawk in the middle of a scene (for example when
it seems stuck), then click it: it opens that room and lists which
character scripts are busy, on which line and where each character stands,
with buttons that jump to those lines. This is the quickest way to find what
a softlock is waiting on.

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
