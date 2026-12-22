# Chrono Cross (NA-PSX) CSR

Cutscene remover for **Chrono Cross**, North American PlayStation release
(SLUS-01041/01080).

A patch for Chrono Cross (PS1, USA) that removes plain text boxes, skips the
scripted parts of cutscenes and skips FMVs, while keeping everything that
changes the game: story flags, items, party changes, battles, room changes,
naming screens, and every choice box (you still make every choice yourself).

This repository has everything needed to build the patch from your own disc
image, test it in an emulator, and change it by hand. No game data is
included; the tools read your disc.

## Using the patch (players and runners)

1. Open **`Chrono Cross CSR Patcher.html`** in Chrome or Edge (double-click it;
   it works offline, nothing is uploaded).
2. Choose your disc 1 `.bin`. The page checks it, patches it and checks the
   result.
3. Click **Save patched disc**. It writes `Chrono Cross (Disc 1) [CSR].bin`
   and `.cue` next to your original. Load the `.cue` in your emulator.

The disc must be the USA release as a raw `.bin` (2352-byte sectors). Disc 2
is not done yet.

## Scene editor

Double-click **`Scene Editor.bat`** in the repository folder (Windows, needs
Python 3.9+ installed). No IDE or terminal needed. The first time, it asks
you to pick your original disc 1 `.bin`; after that it remembers it. Set your
BizHawk Lua folder once under **Settings** in the editor.

It opens in your browser: browse every room's scripts with the dialogue and
character labels shown, skip / remove / teleport / change a wait with one
click, see what each change would affect, build and send to BizHawk. See
[docs/EDITOR.md](docs/EDITOR.md).

**Your edits are saved only on your computer until you send them in as a
pull request.** See [docs/COLLABORATING.md](docs/COLLABORATING.md).

## Building it yourself

Needs Python 3.9+ and nothing else.

```
python -m csr.build --disc1 "path/to/Chrono Cross (Disc 1).bin" --out build
```

That writes the patched disc, a `.ppf` patch, the patcher page, the Lua table
for in-emulator testing and `event_skips.csv` (one line per cutscene skip).
`--no-disc` builds only the Lua table and CSV (a few seconds).

## Layout

| Path | What it is |
|---|---|
| `csr/` | The tools (Python package). Start with `patches.py` and `hand_patches.py`. |
| `csr/editor/` | The scene editor (start it with `Scene Editor.bat`). |
| `Scene Editor.bat` | Double-click to start the scene editor. |
| `csr/editor_patches.json` | Patches made in the editor, plus turned-off skips, untouched characters, fades and room names. The build merges it with hand_patches.py. |
| `csr/locked.json` | Rooms that have been play-tested and locked: later rule changes can't change them (see docs/TESTING.md). |
| `csr/labels.json` | Who each character in each room is (shown in the editor). |
| `csr/knowledge.json` | What is known about each opcode (known / guessed / unknown). |
| `csr/hand_patches.py` | **The file to edit by hand**: hand-made skips and switches to turn off one skip. |
| `csr/opcodes.json` | Opcode names and lengths for the field-script language. |
| `lua/cc_csr.lua` | BizHawk script: applies the same patches live and logs any text that gets through. |
| `lua/cc_bridge.lua` | BizHawk script: lets tools drive the game through files (see docs/BRIDGE.md). |
| `csr/bridge_poke.py` | Writes bridge commands that load a savestate with the patched or original script in RAM. |
| `patcher/template.html` | The offline patcher page (the build fills in the patch data). |
| `docs/` | How everything works and how to change it. |
| `research/` | Scripts used while reverse engineering (not needed to build). |

## Documentation

Start with **[docs/QUICK-REFERENCE.md](docs/QUICK-REFERENCE.md)** (one page),
then **[docs/PATCHING-GUIDE.md](docs/PATCHING-GUIDE.md)** to patch a scene
yourself.

- [docs/PATCHING-GUIDE.md](docs/PATCHING-GUIDE.md): the full method for shortening a scene safely, every pitfall found so far, worked examples.
- [docs/EDITOR.md](docs/EDITOR.md): the scene editor.
- [docs/COLLABORATING.md](docs/COLLABORATING.md): how your local changes (names, patches) get shared: the PR button, personal branches.
- [docs/CONTRIBUTING-FINDINGS.md](docs/CONTRIBUTING-FINDINGS.md): how to share an opcode or anything else you work out.
- [docs/BRIDGE.md](docs/BRIDGE.md): driving BizHawk from scripts to test and compare against the original.
- [docs/PROGRESS.md](docs/PROGRESS.md): what is done, room by room, and what is left alone on purpose.
- [docs/HOW-PATCHES-WORK.md](docs/HOW-PATCHES-WORK.md): the three kinds of patch and the safety rules.
- [docs/MANUAL-EDITS.md](docs/MANUAL-EDITS.md): turning a skip off, writing your own, worked examples.
- [docs/TESTING.md](docs/TESTING.md): testing in BizHawk, reading the log, savestates to RAM.
- [docs/FINDINGS.md](docs/FINDINGS.md): reference for RAM addresses, the script interpreter, file formats.
- [docs/KNOWN-ISSUES.md](docs/KNOWN-ISSUES.md): what is broken or not done yet.

## Is it safe?

Everything here is plain Python, Lua and one HTML page; read any of it. The
patcher page runs entirely in your browser and never uploads your disc. The
build only reads your disc image and writes new files next to it in `--out`.

## Credits

Opcode names started from [cc_fd](https://github.com/Orlha/cc_fd) by Orlha,
a Chrono Cross field-script decoder; lengths and meanings were then checked
and corrected against the game itself (Claude helped a ton with finding Memory Addresses - see docs/FINDINGS.md). Background on
the file formats: [Chrono Compendium](https://chronocompendium.com).

## Roadmap

1. Sections 2-7 of the run (disc 1), then disc 2. Section 1 is done and
   locked; section 2 is in progress (see docs/PROGRESS.md).
2. Scene editor: next are a facing helper (compute the rotation a walk ends
   with), "place character here" from the BizHawk position, testing straight
   from a savestate taken in the room.
3. Text editing (needs re-encoding and size handling for the compressed
   script and message files).
