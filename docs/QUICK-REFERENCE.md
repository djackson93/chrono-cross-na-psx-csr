# Quick reference

One page to read at the start of a work session (person or AI). Details
are in the linked docs; this file only points.

## Project

Chrono Cross (NA-PSX) CSR: removes cutscenes and dialogue from Chrono Cross
(USA, SLUS-01041) and changes nothing else. Status: split 1 of 7 done
([PROGRESS.md](PROGRESS.md)). Owner's rules ([PATCHING-GUIDE.md §1](PATCHING-GUIDE.md#1-the-goal-and-the-rules)):
keep choices, naming/party screens, item boxes, machinery, speedrun-trick
text; skip everything else; scenes start visibly and land on their end state.

## Commands

```
python -m csr.build --disc1 D1.bin --out build --no-disc        # Lua table + CSV (seconds)
python -m csr.build --disc1 D1.bin --out build                  # + disc, .ppf, patcher (milestones only)
python -m csr.decompile --disc1 D1.bin --file F --range A-B     # read a script
python -m csr.editor --disc1 D1.bin --lua-dir LUA           # scene editor in the browser
python -m csr.bridge_poke --disc1 D1.bin --state S --slot N --id I --out cmd.txt [--orig]
```

`file = 368 + 3 × map`. Hand patches: `csr/hand_patches.py` (`HAND`,
`DISABLED`, `UNTOUCHED`, `OFF_ROOMS`) + `csr/editor_patches.json` (editor).
Generator: `csr/events.py`. Opcode knowledge: `csr/knowledge.json`.

## RAM (PS1 addresses)

script base ptr `800E14B8` · actors ptr `800E257C`, count `800E2578`, stride
`0x278` (+0x228 script pos, +0x3C/+0x44 X/Z 16.16, +0xFA rotation, +0x1B8 /
+0x23C colour) · vars `800E57A0` (+n = var n; var0 story, var6 map, var2
entrance) · control word `800E411C` · text section ptr `800E41B8` · music
volume `8008AC45`. Savestate: `Core.bin` byte 6 = RAM.

## Bytes you write most

`01 LL HH` jump · `0C` NOP · `25 X Z C0 00 80` teleport · `30 lo hi|80`
face · `07/09 ent 2s` run script async/blocking · `36 1/0 ent` show/hide ·
`2D n 80` wait · `A8 01/00 n 80` fade out/in · `88 s 80` song · `FE1D f 80 v 80`
volume · `6C v 80` story · `15 var c 40` var |= c · `5A room 80 ent 80` +
`3B` change room · `5E 00 00 80 5E 01` camera back instantly · `84…85`,
`86 00 86 01` party split / wait / regroup · `C0 ent` release animation.

## Before calling a scene done

Run down [PATCHING-GUIDE.md §4](PATCHING-GUIDE.md#4-things-that-break-when-you-skip-and-the-fix-for-each):
animations released, music volume, visibility per character, scripts not
interrupted mid-way, machinery untouched, RUNs re-issued, branches (party
member present / absent, choice answers), camera handed back, controls on,
facing, party regroup, models, end instruction at the original position.
If the skip leaves rooms early, diff `peek 800E57A0 2048` against the
original at the same moment ([PATCHING-GUIDE.md §6](PATCHING-GUIDE.md#6-checking-that-nothing-lasting-was-lost)).

## Testing loop

Edit `hand_patches.py` → build `--no-disc` → copy `build/cc_csr_table.lua`
to the Lua folder → bridge `reload_csr` (new id!) → test from a savestate
taken **before** entering the room (or `bridge_poke` for one taken inside).
