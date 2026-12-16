# Progress

The speedrun is split into 7 sections. **Split 1 (start → Viper Manor →
waking up in Guldove) is done and play-tested.** Disc 2 is not started.

Everything not listed here uses the automatic rules (text removal,
generated cutscene skips, movie skips); see `build/event_skips.csv`.

## Hand-made scenes (split 1)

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

## Next

- Split 2 onward (Guldove → …).
- Check the two "Kid not in party" versions of the map 158 and 165 scenes
  in play (bridge-tested only with Kid in the party).
- Rebuild the ISO and the patcher page at the next milestone.
