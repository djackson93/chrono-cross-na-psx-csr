# Known issues and to-do

## Open

- **Untested branches**: the "Kid not in the party" versions of the Harle
  scene (map 158) and the Lynx/Viper scene (map 165) are written but not
  played; same for starting the Lynx fight by talking to Viper.
- **Map 170 (Viper lab)**: one hand patch still teleports a cage straight to
  its final spot; under the machinery rule it could play its original drop.
- **The 20 maps the machinery rule changed** (18, 72, 90, 112, 119, 143, 144,
  161, 170, 177, 191, 192, 196, 345, 371, 386, 393, 430, 493, 504) skip a bit
  less than before; only the section 1 ones have been played.
- **Blinds in Serge's room** (old report): pressing X on the blinds after the
  opening once left the player stuck. Not seen again since the C0 / branch
  fixes; recheck.
- `until_free` in the bridge is unreliable during fades.

## Not done yet

- The rest of section 2, sections 3-7, disc 2.
- Movies not started from a room script (title intro, battles, world map).
- Writing the choice-message trims into the disc build (they are applied in
  RAM by the Lua only; the ISO build must rebuild the message subfile).
- A general rule for "an NPC walks up, talks, leaves" scenes (done by hand
  so far).
- Scene editor: some maps have no background drawn from the disc yet (the
  editor falls back to a BizHawk capture for those).
- Off-route choice branches: the speedrun route is what gets play-tested;
  other answers are checked by reading the script (they must never
  softlock), not all of them in play.

## Tested in play

Every locked room (`csr/locked.json`, listed in [PROGRESS.md](PROGRESS.md)),
plus text removal, shops and choice boxes across Arni, Termina and Viper
Manor. Section 1 was also played start to finish on the patched ISO.
