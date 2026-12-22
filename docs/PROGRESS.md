# Progress

Progress is counted in the speedrun's 7 **sections**.

- **Section 1** (start → Viper Manor → waking up in Guldove): done,
  play-tested on the patched ISO and locked.
- **Section 2** (Guldove onward): in progress. Done so far: Guldove, the
  boat to Termina and Glenn, the ghost ship, Solt & Peppor, the Devas and
  the Fire Dragon (see below).
- Disc 2 is not started.

"Locked" means the room was play-tested and is built from a saved snapshot,
so later rule changes can't change it ([TESTING.md](TESTING.md#locking-tested-rooms)).
`csr/locked.json` has a note for every locked room.

Everything not listed here uses the automatic rules (text removal,
generated cutscene skips, movie skips); see `build/event_skips.csv`.

## Hand-made scenes (section 1)

| Map | File | Scene | What the CSR does |
|---|---|---|---|
| 26 | 446 | Opening dream, teleporter | keeps Serge's walk + camera, skips waits and heartbeats (skipping all of it froze the next room) |
| 29 | 455 | Radius (Arni) | talk to mom → fight → Radius naming + party screen → room music back |
| 30 | 458 | "Leave my house" | the man walks in, then straight to him leaving |
| 32 | 464 | Wake-up after Cape Howl | fade in → Leena/Poshul naming right away → end state |
| 56 | 536 | Opassa Beach with Leena | trigger → both choices → movie (skipped) |
| 57 | 539 | Waking up on Opassa Beach | lasting state only (lineup, flags, villager, music) |
| 62 | 554 | Cape Howl | short Kid entrance; after the battle straight to Kid's naming; all 3 "Travel together / Refuse" choices; walk-away after refusing 3× skipped |
| 65 | 563 | Kid's choices | between answers |
| 67 | 569 | Fossil Valley, Solt & Peppor | placed at the battle spot facing the right way |
| 78 | 602 | Termina | Glenn's walk shortened, Kid on the stairs: only the choice, item and party screen; music fixed |
| 142 | 794 | Viper Manor gate | trigger → positions → Charge / Plan / Leave → fight |
| 158 | 842 | Hidden switch, Harle | guards run at you as in the original; elevator original; Harle teleports to Serge, kiss, leaves |
| 161 | 851 | Marcy | talk → disguises off → Belthasar's speech (map 185) → fight; post-battle end state |
| 165 | 863 | Lynx & Viper | bookshelf opens (original) → Lynx/Viper in place (Lynx's fade-in kept) → fight; after the fight straight to Guldove (map 220: forced menu, wake-up) |
| 170 | 878 | Viper lab | pendant → trap (party stands up as in the original) → everyone placed → fight |

## Hand-made scenes (section 2, so far)

| Map | File | Scene | What the CSR does | Locked |
|---|---|---|---|---|
| 214 | 1010 | Guldove, Doc's room | Doc/Harle scene cut; Kid talk → choices → party screen, both answers | yes |
| 220 | 1028 | Guldove, Korcha's house | wake-up (short fade), Korcha/Macha boat scene cut | yes |
| 224 | 1040 | Guldove shrine | scene cut, fade while Serge walks in so the skip is visible | yes |
| 227 | 1049 | Outside Korcha's house | no waiting on removed text | no |
| 204 | 980 | Guldove dock | "yes" to Macha → straight to Termina (boarding and boat trip skipped) | yes |
| 251 | 1121 | Sea (Guldove → Termina) | boat no longer follows the guide | no |
| 78 | 602 | Termina, Glenn | fade out while the party walks up, Glenn placed, fade in (amended into the section 1 lock) | yes |
| 114 | 710 | Termina docks, Glenn & Macha | choices, both naming screens; Macha's walk-off kept if she isn't recruited; boat → straight to the sea map | yes |
| 269 | 1175 | Fog choice | into the fog → straight onto the deck | yes |
| 262 | 1154 | Ghost ship deck | pirate runs up → fight 1 → Polly drops in → fight 2 → Fargo in place → fight 3 → below deck; after the Fargo fight: short look, fade out, world map | yes |
| 267 | 1169 | Below deck | wake up → short pause → skeleton bursts in → fight → control | yes |
| 263, 264, 266, 270 | 1157, 1160, 1166, 1178 | Key search | locked door note and every pirate tied to the key left exactly as the original (key RNG) | yes |
| 272 | 1184 | Ghost fight on deck | after the fight straight to Fargo's room | yes |
| 271 | 1181 | Fargo's room | straight to Serge's "Aye-aye, Cap'n!" choice → fight | yes |
| 300 | 1268 | Solt & Peppor | no leftover boxes after the fight (both win and run) | no |
| 307 | 1289 | The Devas | no "That's far enough!!!" box: music, they walk in, fight | yes |
| 308 | 1292 | Fire Dragon | automatic rules | yes |

## Left as in the original (on purpose)

| Where | What | Why |
|---|---|---|
| map 150 (file 818) | whole room off | "Guard Skip" speedrun trick uses the guards' text and timing |
| map 167 (file 869) entity 5 | passphrase guards | the password exchange |
| map 154 (file 830) entity 4 | Karsh's 20 text boxes at the gauntlet chest | part of the run |
| map 153 (file 827) | statue turning, wall opening | machinery |
| map 158 (file 842) | elevator descent | machinery |
| map 170 (file 878) `0x045B` | 120-frame wait after the trap | lets the party's fall script stand them up |
| maps 192 / 168 | dial number box, wall code | number and value boxes are kept |
| maps 263, 264, 266, 270 (key pirates) | key-duty pirate, the pirate blocking the way, the three who may hold the key, the locked door's note | the key RNG and its routing depend on them |

## Next

- The rest of section 2, then sections 3-7.
- Lock maps 227, 251 and 300 once they are confirmed in play.
- Check the two "Kid not in party" versions of the map 158 and 165 scenes
  in play (bridge-tested only with Kid in the party).
- Rebuild the ISO and the patcher page at the next milestone.
