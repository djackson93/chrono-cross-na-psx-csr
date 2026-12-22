"""Hand-made patches and switches. This is the file to edit by hand.

HAND: room file -> list of (script offset, original bytes, new bytes, note).
  If a room is listed here, its generated cutscene skips are NOT used (movie
  and text skips still are). Offsets are bytecode offsets, the same numbers
  the decompiler prints (python -m csr.decompile ...). Bytes are hex.
  Each patch is only applied if the original bytes match exactly.

DISABLED: room file -> set of offsets whose generated patch (cutscene, movie
  or text box) should be left out. Use this to switch off one skip that causes
  trouble without touching anything else. Offsets come from the decompiler,
  event_skips.csv, or the CSR Lua log.

Room file numbers: file = 368 + 3 * MAP_ID for normal rooms (the CSR Lua
overlay shows both).
"""

HAND = {
    # Cape Howl intro (map 65): entering through entrance 2 plays Serge at the
    # tombstone, then SET_NEXT_ROOM(62, 2) starts the Kid scene. Everything in
    # between only touches this room's characters (checked: no story vars, party
    # or room changes in any called script), so it is one jump to the room change.
    # Viper Manor lab (map 170): after the trap -> everyone in place -> battle
    878: [
        (0x0D73, '4300c403a2fec07880008043014300e50198fec0788000804301430081010000c0788000804301300088cb00', '25b6033700c000803000880c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c00', 'Viper lab: Luccia (0x11) s6 -> where her walks end (s8: 03B6,0037), facing 8800'),
        (0x09E1, '4701410a803f006aff1a0498fee03f01c600048001803f006aff1a04d4fee03f012d0f803f006aff1a0498fee03f01c600048001803f006aff1a04d4fee03f012d0f803f006aff1a0498fee03f01c600048001803f006aff1a04d4fee03f012d0f803f006aff1a0498fee03f01c600048001803f006aff1a04d4fee03f012d0f80256aff1a04c0008000', '4701410a80256aff1a04c000800c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c00', 'Viper lab: guard 0x0B s6 -> final spot, 47 01 and speed 10 as the original leaves them'),
        (0x084C, 'c6000280008047013f00a600e7ffa2fee03f0100', '470126a600e7ffa2fee00c0c0c0c0c0c0c0c0c00', 'Viper lab: guard 6 s6 -> final spot (with height), 47 01'),
        (0x0B68, '102c04000c40022c04001043820b272c04132c04200040016e0b00', '102c04001040272c040c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c00', 'Viper lab: entity 0x0E s6: effect counter set to its end value 0x1000'),
        (0x0118, '430095010000c0b4800080430100', '2595010000c000800c0c0c0c0c00', 'Viper lab: party slot 1 s5 -> end of its walk (fall script finishes first: 0x18 s4 keeps its wait)'),
        (0x01C2, '4000010001000000e0788040014000950100000000e0788040012595010000c0008000', '2595010000c000800c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c00', 'Viper lab: party slot 2 s5 -> end of its walk (fall script finishes first: 0x18 s4 keeps its wait)'),
        (0x0281, '4000010002000000e0788040014000950101000000e0788040012595010100c0008000', '2595010100c000800c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c00', 'Viper lab: party slot 3 s5 -> end of its walk (fall script finishes first: 0x18 s4 keeps its wait)'),
        (0x11AB, '2d3c800701252d0a800702252d0a8009032586008601be00', '2d3c8009012509022509032586008601be0c0c0c0c0c0c00', 'Viper lab: entity 0x18 s4: keep the 60-frame wait (lets the party fall script finish and stand them up), then party to its spots, regroup'),
        (0x06A2, '31110088e3110c0004e231ff008031fe008031fd0080091126a90e0280c600038000802d3c80fe0c001131110080e3110d0008e2605d00000048001e00e05d01090b2633110be3110e0008e25d007eff48001e00e05d01a90e0080fe0c011131110088cc11c100110b81c101a9118280c411e3110f0008e2a91101802d0880c011c100110b81c101a9118180c411e311100008e2a91101802d0880c011992204008002220400004060079922040180101a00220400e3fe110008e2016c07101a00220400e3ff120008e2a9110480e311130008e209112799220400800222040000409a079922040180101a00220400e3fe140004e201a607101a00220400e3ff150004e231110088cc11a9118380c411e311160004e2a91101802d0880c011a9110480091128e311170004e2e311180004e2e311190008e2090e26a90e0280310e0088a9ff0480a9fe0480a9fd0480c600038000802d3c800d', '31ff008031fe008031fd0080091126a90e0280fe0c001160090b26fe0c0111a91104803600120906267548020080091824090e26a90e0280310e0088a9ff0480a9fe0480a9fd04800c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0d', 'Viper lab: Luccia scene (CALL 06A2, only from 04DE) -> lasting effects only: party facing, everyone placed (compacted scripts), anims, 36 00 12, bg anim 75, party regroup'),
    ],
    # Viper Manor gate (map 142): trigger -> party into position -> choice -> Charge straight into the battle
    # Viper Manor (map 161): talking to Marcy goes straight to Belthasar's speech (map 185), then the fight
    851: [
        (0x0403, '2cfe1d7880008033ff04ccff8452023a030f02f303dd012703fc008000800080010101855f043304ffe3040b0008e2e3040c0008e2990a040080020a040000404a04990a040180101a000a04009e0a04e00d0008e2e3040e0008e231ff0088ccffbf0080bf01a9808080c480a98001802d0880c08031ff0080ccff59c60006800080990404008099060401809908040280d9fd800404dad9fe800604dad9ff800804da160801070040c100040981c101a9048180c404e3040f0008e2a90401802d0880c004754a020080090524090424090525070526090425090527e305100008e2e304110008e2330504cc05e305120008e2e0130008e23305ffcc05e305140008e2e305150008e2fe1401e305160008e2c6016b818080288000800711242d2880fe290080fe0200805ab98000803b00', '2cfe1d78800080990404008099060401809908040280d9fd800404dad9fe800604dad9ff800804da160801070040fe1401fe290080fe0200805ab98000803b0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c00', 'Marcy talk (entity 6 s3): music fade, party out of disguise (models + var 0108), then straight to the fade into map 185 (Belthasar speech); skips party split, lines, ladder/Belthasar walk, shake'),
        (0x07CE, 'a80100800701250702250703250904265f04c100040980c101a9048380c4042d0580a80050802d64806200805080008000800080e3043c0008e26200800080008000800080a90401802d0880c0049404802408071125a9048480c404090428605e0050805e01070d250905282d3c8033ff0533fe0533fd05e3053d0008e2e3053e0008e2e3053f0008e2e305400008e200', 'a80100800701250702250703250904265f04a8005080090428605e0000805e0109052833ff0533fe0533fd050c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c00', 'post-battle (entity 8 s4): party spots, Marcy s6, fade in, Marcy gone, camera instant, Belthasar at his spot, party faces him; no anims, waits or lines'),
        (0x0262, '410a803d0102804300c6fd9ffcc0b48000804301fe5c00040080fe5c010401804300ccffbcfac0b480008043014300ccff61f9c0788000804301340100', 'fe5c00040080fe5c0104018025ccff61f9c0008034010c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c00', 'Marcy s8 (post-battle exit): straight to the end of her walk, keep FE5C, 34 01 as the original'),
        (0x03BE, '43000f02fc03c07880008043014300e2002902c0b480008043014300e4fd9600c0f0800080430130008400', '25e4fd9600c000803000840c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c00', 'Belthasar s8 (post-battle): straight to the end of his walk, facing 0400'),
    ],
    # Viper Manor (map 158): guards after the hidden switch run at the party as in the original
    842: [
        (0x0260, 'e381000004e2330580cc05a9050480e305010008e2c100051681c101a9058080c405a9050180e305020008e2a9810480e381030004e2330581cc05e305040008e2e381050004e22d0880c00531050084cc05c100051680c101a9058380c405a9050180e305060008e2330580e305070008e22d0880c005c100051681c101a9058180c405e305080008e2e305090008e2a9810180e3810a0004e2a9050480e3050b0008e2a9058180c405a90501802d0880c005e3050c0008e2bf0081bf01a9818180c481a98101802d0880c081e3810d0004e2e3050e0008e2330581e3050f0008e2a9810480e381100004e2a9810880c481e381110004e2e305120008e2e305130008e2e305140008e2c100051680c101330580cc05a9058080c405e305150008e2071425090525e381160008e20d', 'c100051680c101330580cc050714250905250c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0d', 'map 158 Harle scene (Kid in party): no lines/anims; load her anim set, face Serge, party regroup (0x14 s5) + her exit with the kiss (s5)'),
        (0x038F, '330580cc05a9050480e305170008e2c100051681c101a9058080c405a9050180e305180008e2a9060480e306190004e2330506cc05e3051a0008e2e3061b0004e22d0880c00531050084cc05c100051680c101a9058380c405a9050180e3051c0008e2330580e3051d0008e22d0880c005c100051681c101a9058180c405a9050180e3051e0008e2e3051f0008e2a9060180e306200004e2a9050480e305210008e2a9058180c405a90501802d0880c005e305220008e2c100060181c101a9068180c406a90601802d0880c006e306230004e2e305240008e2330506e305250008e2a9060480e306260004e2a9060880c406e306270004e2e305280008e2e305290008e2e3052a0008e2c100051680c101330580cc05a9058080c405e3052b0008e2071425090525e3062c0008e20d', 'c100051680c101330580cc050714250905250c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0d', 'map 158 Harle scene (Kid not in party): same as above'),
        (0x04EB, '430000006ef6c0688100804301a105aa80aa80aa8000', '250000acf4c00080a105aa80aa80aa800c0c0c0c0c00', 'map 158 Harle s4: teleport straight to her kiss spot (end of s5 first walk), tint as original'),
        (0x0501, '43000000acf4c0b48000804301', '0c0c0c0c0c0c0c0c0c0c0c0c0c', 'map 158 Harle s5: already on the kiss spot, no walk'),
        (0x059B, '430000002ef5c0788000804301c100050181c101a9058180c405e02f0004e200', '0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c00', 'map 158 Kid NPC s4 (Kid not in party): no walk to Harle, anim or line (s5 walked her back to the same spot)'),
        (0x05BB, '430007018af5c0788000804301', '0c0c0c0c0c0c0c0c0c0c0c0c0c', 'map 158 Kid NPC s5: already at her spot, no walk'),
        (0x0622, '0908262d3c80330cff330dffe30d310000e2', '0908262d2880330cff330dff0c0c0c0c0c0c', 'map 158 hidden switch guards: wait 40 frames so their run setup (s4: speed 14, run anim, camera pan) finishes before the run at 0634; guards face Serge'),
        (0x0979, '2db48030008c070d24e0370000e24114803d0102804300c800da01c078800080430130008c00', '30008c070d244114803d01028030008c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c00', 'map 158 guard 0C s4: no wait or line; start 0D s4, run speed and run anim, facing as original'),
        (0x0A2B, '2d1e8030008c4114803d0102805c002cffc6011e00e000805c0f30008c00', '30008c4114803d0102805c002cffc6011e00e000805c0f30008c0c0c0c00', 'map 158 guard 0D s4: no 30-frame wait; run speed, run anim, camera pan as original'),
    ],
    # Viper Manor (map 165): Lynx and Viper behind the bookshelf -> fight
    863: [
        (0x011D, '9401802801090524012c01600905255ac98004803b015f01', '1506010000406c3480a8013c802d3c805adc8004803b0c0c', 'map 165 after beating Lynx: fade out straight to Guldove (map 220 entrance 4: forced menu + wake-up). Lasting state of the skipped rooms 165/201/162/186/144: var 0106 bit 0 (map 162), SCENARIO 52 (map 144); vars 0038/0188 are set by the room loads themselves (bridge-checked)'),
        (0x0A30, '9401803b0a090524013e0a0905255ac98004803b016e0a', '1506010000406c3480a8013c802d3c805adc8004803b0c', 'map 165 same, for the fight started by talking to Viper'),
        (0x0161, '2d0880b20101805fff840000820078009cff88ff9cfffc008c008c008c0000008509ff24e381000008e209ff25bf0081bf01a9818180c481e381010008e2a981018031810084cc81a9810480e381020008e2360106350006360107350007090e247548020080070d243181008c0906242d3c80e381030004e2a9060480e306040008e2e381050004e2e306060008e2090724070626e307070004e2fe63882b808a070625090725e307080008e2e381090004e2090d25070d26070f25090726e3070a0008e2e3810b0004e2e3070c0008e2c100060581c101a9068180c406e3060d0008e2a90601802d0880c006090727e3070e0008e2a9818180c481070728a98101802d0880c081e3810f0004e2e307100008e2fe638831808aa9810880c481e381110008e2a9fe0880a9fd0880b2000d', '360106350006360107350007090e247548020080b2010180840000fcfef000d4fe10ffd4fefc008c008c008c00000085090624090724090d25070d268201085881fe638831808ab2000c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0d', 'map 165 Lynx/Viper (Kid in party): shelf opens as original, party steps back to its pre-fight formation (0F s5 split), Lynx and Viper straight to their fight spots, Lynx colour 7F + glow off (end of entity 0D s5, the fade-in), battle song'),
        (0x044D, 'be36010c070c2431ff008431fe008431fd0084070d2b2d50805f0c8464009cffa00038ff38ff38fffc008c008c008c00000085090c279d0de30c210008e2090c28c1000c0181c101a90c8180c40ce30c220008e2a90c0180310c0084cc0ce30c230008e2a90c0480e30c240008e236010d360106350006360107350007090e247548020080070d24310c008c0906242d3c80e30c250004e2a9060480e306260008e2e30c270004e2e306280008e2090724070626e307290004e2fe63882b808a070625090725e3072a0008e2e30c2b0004e2090d25070d262d0880b2010080070f26090726e3072c0008e2e30c2d0004e2e3072e0008e2c100060581c101a9068180c406e3062f0008e2a90601802d0880c006090727e307300008e2a90c8180c40c070728a90c01802d0880c00ce30c310004e2e307320008e2a90c0880c40ce30c330008e2070c2609072c070729fe638831808ae307340008e2e30c350004e2070728a9ff0880a9fe0880a9fd0880b2000d', 'be36010c090c24360106350006360107350007090e247548020080b201018084460098fef000d4fe10ffd4fefc008c008c008c00000085090624090724090d25070d268201085881fe638831808ab2000c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0d', 'map 165 Lynx/Viper (Kid NPC version): same, plus the NPC (entity 0C) straight to her spot'),
        (0x0971, '430000007602c0b4800080430100', '256e019a01c000803000860c0c00', 'map 165 Lynx s4: teleport to where his s5 walk ends, facing 0600'),
        (0x0A70, '43000000e803c078800080430130008400', '34002500006400c000803000840c0c0c00', 'map 165 Viper s4: teleport to where his s6 walk ends, facing 0400'),
        (0x0D89, '3400c60021810080430000008200c0b4800080430130008ccb00', '34002500008c00c000803000840c0c0c0c0c0c0c0c0c0c0c0c00', 'map 165 entity 0C s4: teleport to where her s6 walk ends, facing 0400'),
    ],
    794: [
        (0x1009, '31a90080e3a9280008e2330406330604cc062d78803104008831060088cc06e306290008e2e3042a0008e2bf00a9bf01a9a98180c4a9e3a92b0008e2a9a901802d0880c0a9', '0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c014e10', 'Viper gate: first visit: skip Kid/guard talk, turns, 120-frame wait, anims -> party split into position'),
        (0x1066, 'e3a92c0008e2bf0080bf01a9808180bf00fdbf01a9fd8180c4fd2d3c80a98001802d0880c080a9fd01802d0880c0fd', '0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c019510', 'Viper gate: first visit after the split: skip talk, anims, 60-frame wait -> seen-flag, lineup restore'),
        (0x10AB, 'bf00ffbf01a9ff8380c4ffe3812d0008e2a9ff01802d0880c0ff', '0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c01c510', 'Viper gate: Charge (Kid in party): skip her anim + line -> Serge walk + split into battle position'),
        (0x10E5, 'bf00ffbf01a9ff8580e3812e0008e2bf00febf01bf00fdbf01a9fe8580a9fd8580c4fd', '0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c010811', 'Viper gate: Charge (Kid in party): skip anims + line after the split'),
        (0x1114, '991c04028033fd80ccfd101a001c04009e1c04e02f0000e23380fdcc80bf0080bf01a9808080c480a98001802d0880c080', '0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c014511', 'Viper gate: Charge (Kid not in party): skip face setup, turns, line, anims'),
        (0x1177, 'bf00ffbf01a9ff8580e3fd300008e2bf00febf01bf00fdbf01a9fe8580a9fd8580c4fd', '0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c019a11', 'Viper gate: Charge (Kid not in party): skip anims + line after the split'),
        (0x119C, 'e306310008e2e304320008e2a9040480a9060480e306330008e2', '0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c01b611', 'Viper gate: Charge: skip guards talk + poses -> battle'),
    ],
    # Termina (map 78): Kid on the stairs - choice kept; item, party screen kept; her walk away skipped
    602: [
        (0x0A7A, '300080cb4200d4feb7fec000804201420000009cffc00080420133ff0a33fe0a33fd0a420000006603c000804201420054016204c000804201340100', '3000802554016204c0008034010c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c00', 'Termina: Glenn walk away (0A/4, only run by 0518) -> placed where his walk ends, 34 01 as the original'),
        (0x051E, '5e005a805e01', '5e0000805e01', 'Termina Glenn: camera back to Serge instantly'),
        (0x03E0, '054021', '0c0c0c', 'Termina first Kid talk: do not lower the music for the (skipped) talk - the restore at 048A came too soon after and left it silent'),
        (0x048A, '054b21', '0c0c0c', 'Termina first Kid talk: no music restore (it was never lowered)'),
        (0x012F, '2d0a8030be8847014200c200de01c000804201470000', '30be88470125c200de01c00080470000000000000000', 'Termina: Serge step-aside (party script 4, only run by 0427 FF/4) -> end spot, no walk'),
        (0x0145, '2d3c80410480420030004901c0008042014105802e0433fe0433fd04ccfd00', '2530004901c000804105802e0433fe0433fd04000000000000000000000000', 'Termina: Serge back in place (party script 5, only run by 046B FF/5) -> end spot, speed 5 as the original leaves it, turns'),
        (0x046B, '07ff45', '09ff45', 'Termina first Kid talk: Serge-back script run blocking, so he is in place before the party regroups (her text no longer holds the scene open)'),
        (0x0FCE, 'a980ff80a9808080c480e304470008e2', '0c0c0c0c0c0c0c0c0c0c0c0c0c01de0f', 'Termina Kid: answer 1: skip Serge nod + Kid line -> CALL 10D5 (item + party screen)'),
        (0x1006, 'a980ff80a9808080c480e304490008e2', '0c0c0c0c0c0c0c0c0c0c0c0c0c011610', 'Termina Kid: answer 2/2: skip nod + line -> CALL 10D5'),
        (0x10E4, 'e3044f0000e22d1e80', '0c0c0c0c0c0c01ed10', 'Termina Kid: 10D5: skip Kid line + 30-frame wait (var 001A writes kept)'),
        (0x116B, 'e304520000e2090489', '0c0c0c0c0c0c017411', 'Termina Kid: 10D5, Kid not in party after the screen: skip her line and walk away -> hidden'),
        (0x1024, 'a980ff80a9808180c4802d0a80e3044a0040e22d0a8031040084cc04a90404802d0a80e3044b0008e2a90401802d0a80330480cc040704682d0a800980662d1e80101a00010440e3044c0008e22d1e80101a000104406200800080008000804d80', '101a000104400980660c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c018510', 'Termina Kid: answer 2/3: skip anims, lines, Kid walk; keep var 001A and the Serge walk -> item text + item'),
        (0x1094, '2d2880e3044e0008e2090489', '0c0c0c0c0c0c0c0c0c01a010', 'Termina Kid: answer 2/3 after the item: skip wait, Kid line and walk away -> hidden'),
    ],
    # Fossil Valley (map 67): Solt & Peppor walk to the battle
    569: [
        (0x03FF, '3d010280410c80420013f49fffc0008042013c048000', '3d010280410c802513f49fffc00080302f823c048000', 'Fossil Valley: Solt walk to battle spot -> placed there, facing the way the walk faces (start/end from INIT and script)'),
        (0x0450, '3d010280410c8042007ff41d00c0008042013c048000', '3d010280410c80257ff41d00c000803015823c048000', 'Fossil Valley: Peppor walk to battle spot -> placed there, facing the way the walk faces (start/end from INIT and script)'),
    ],
    # Map 30: man tells you to leave his house - he walks in, then straight to the end state
    458: [
        (0x041B, '0800652d3c806200803280008000800080e3040a0000e2080466090165860086012d0a80940c8058040284000010465204098068015504098c67015b040980682d0a800904672d1e80940c807d04028400001046770409806a017a04098c6901800409806a2d1e80cfff0080cffe0080cffd00800904682d1e8008086509046909046a2d1480', '8600860109806acfff0080cffe0080cffd008009086509046909046a0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c01a104', 'Map 30 leave-my-house: after the man walks in: skip camera, talk and reactions; party regroup, CF x3, then (blocking) party split + Serge to final spot, man to his final spot -> end of scene'),
        (0x04F2, '2d148084e102dfff38020900b50235fffc648400849c8b000000852d2880cfff8080cffe8080cffd80803301043302043303042d328009016d00', '84e102dfff38020900b50235fffc648400849c8b00000085cfff8080cffe8080cffd808033010433020433030409016d00000000000000000000', 'Map 30 leave-my-house: entity 8 script 5 (only run by this scene): party split + wait for it, CF, turns, Serge walk script - no waits'),
        (0x01AB, '42007302c0ffc00080420130008800', '257302c0ffc000803000883c048000', 'Map 30 leave-my-house: party script 13 (only run by entity 8 script 5): Serge placed at the end of his walk'),
        (0x02A4, '42005001bbffc000804201fe318000', 'fe3180000000000000000000000000', 'Map 30 leave-my-house: man script 9 (only run here): keep FE31, drop the walk (replaced by his final spot)'),
        (0x02B3, 'fe322d0a8042004cffa000c0008042013000823c05808e0000', 'fe32254cffa000c000803000823c05808e0000000000000000', 'Map 30 leave-my-house: man script 10 (only run here): his final spot/facing/anim, 8E 00'),
    ],
    # Wake-up after Cape Howl (map 32): fade in -> renames (music 22) -> music 55 -> item -> control
    464: [
        (0x076E, '2d148036010b883780fe1d7f8078802d508009026c3301022d288009026d2d1e8036000bfe1d0a8000802d14808816802d1e80', '09026c33010209026d36000bfe1d0a8000808816802d1e800c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c01a107', 'Map 32 wake-up: Leena+Poshul: recruits end poses, song 22 for rename'),
        (0x07B7, '2d1e800903733303012d14803301036200802880008000800080e38c170000e22d1480', '0903733303013301030c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c01da07', 'Map 32 wake-up: between renames'),
        (0x07F0, '0903652d1e80fe1d1e8000802d328088378036010b2d1e801584000c0040016508', '090365fe1d1e80008088378036010b1584000c00400c0c0c0c0c0c0c0c0c016508', 'Map 32 wake-up: after renames: music back to 55, var0084|=0C -> ending'),
        (0x0689, '2d148036010b883780fe1d7f8078802d50800903703302032d0a803301032d28800903712d1e8036000bfe1d0a8000802d14808816802d1e80', '09037033020333010309037136000bfe1d0a8000808816802d1e800c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c01c206', 'Map 32 wake-up: one recruit: end pose, song 22 for rename'),
        (0x06D8, '2d1e80fe1d1e8000802d328088378036010b2d1e80', 'fe1d1e80008088378036010b0c0c0c0c0c0c01ed06', 'Map 32 wake-up: after rename: music back to 55 -> ending'),
        (0x0865, '098167', '019d08', 'Map 32 wake-up: ending - skip the talk and turns (rotations/anims only) to the Kid item check'),
        (0x08BE, '3381802d1e800981696200800080008000800090e3811d0008e23380812d1e80098165', '0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c01e108', 'Map 32 wake-up: ending: skip Kid talk, keep item text + item'),
        (0x04C3, 'fe5a01256b0143fec0008030008a2d048034002d46804200c800dafec0008042012d0a802e023c0480fe5a0000', 'fe5a0125c800dafec0008034002e023c0480fe5a00000000000000000000000000000000000000000000000000', 'Map 32 wake-up: Poshul walk-in (entity 3 script 18) -> end state'),
        (0x0362, 'fe5a0125530191fec0008030008a2d048034002d3c80420061009dffc0008042014200d6ffbf01c00080420130008a00', 'fe5a0125d6ffbf01c00080340030008a0000000000000000000000000000000000000000000000000000000000000000', 'Map 32 wake-up: single recruit walk-in (entity 3 script 10) -> end state'),
        (0x022D, 'fe5a01251e01c8fec0008030008a2d048034000803722d3c80420061009dffc0008042014200d6ffbf01c00080420130008a00', 'fe5a0125d6ffbf01c00080340008037230008a0000000000000000000000000000000000000000000000000000000000000000', 'Map 32 wake-up: Leena walk-in (entity 2 script 10) -> end state, no walk/wait'),
        (0x02A2, '3000842d1e803c0480e0000000e200', '3000843c0480000000000000000000', 'Map 32 wake-up: entity 2 script 12 end state'),
        (0x02B1, '3c0180e0010000e2bf0002bf013c8280c4fb2d1e80e0020000e22e803c01802d1480bf0002bf013c8080c4fbe0030000e23c0480300c862d1e806200800080008000800880e0040000e22e803c01802d1e80bf0002bf013c8080c4fbe0050000e2fe5a0000', '300c86bf0002bf013c8080fe5a00000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000', 'Map 32 wake-up: entity 2 script 13 end state'),
        (0x044F, '3000842d1e803c0480e00b0000e200', '3000843c0480000000000000000000', 'Map 32 wake-up: entity 3 script 16 end state'),
        (0x045E, '3c0180e00c0000e2bf0003bf013c8280c4fb2d1e80e00d0000e22e803c01802d1480bf0003bf013c8080c4fbe00e0000e23c0480300c862d1e806200800080008000800880e00f0000e22e803c01802d1e80bf0003bf013c8080c4fbe0100000e2fe5a0000', '300c86bf0003bf013c8080fe5a00000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000', 'Map 32 wake-up: entity 3 script 17 end state'),
    ],
    563: [
        (0x04F0, '2d4b80', '01bc05', 'Kid choices (map 65): after the white fade-in starts -> choice 1'),
        (0x0603, 'a9808080', '0c014008', 'Kid choices (map 65): choice 1 Travel together -> white fade + room change'),
        (0x064A, 'c100813b80', '0c0c019a06', 'Kid choices (map 65): choice 1 Refuse -> choice 2'),
        (0x07F0, 'a9800180', '0c014008', 'Kid choices (map 65): choice 2 Travel together -> white fade + room change'),
        (0x06D0, '2d0f80', '010807', 'Kid choices (map 65): choice 2 Refuse -> choice 3'),
        (0x07A2, '2d0f80', '014008', 'Kid choices (map 65): choice 3 Travel together -> white fade + room change'),
        (0x0744, 'a9810180', '0c016c07', 'Kid choices (map 65): choice 3 Refuse -> white fade, Kid leaves party, back to Cape Howl'),
        (0x0423, '680280ff80ff80ff8001800780240909253501fe3501fd6802', '3501fe3501fdfe290580fe290680fe020180fe0c0180016d04', 'Cape Howl intro: keep party 35 flags, FE29 x2, FE02, Serge FE0C; -> SET_NEXT_ROOM(62, 2)'),
    ],
    # Cape Howl (map 62): tombstone -> straight to the party changes / Kid joining
    # (FMV 5 is skipped as usual). Pre-battle positions checked against a clean-run
    # savestate: Karsh's walk-in ends at (197, 6) exactly as at the battle start.
    554: [
        (0x0C9D, '6802800080008000805a80070d242d0f80022804320043b90c07fe33022a04320043c70c2d058007fd3307042407052409062473011880140d', '6802800080008000800a80fe0c0104fe0c0105fe0c0106fe22058078802080fe2206807880108007042407052407062435010736000701a60d', 'Cape Howl: skip walk-ins, waits, dialogue, camera, white fade; keep Dragoon force-facing, ambient volume, entity 7 hidden; place Karsh/Zoah/Marcy via their shortened walk-in scripts -> party changes, Kid joins'),
        (0x05DD, '4200c5000600c00080420100', '25c5000600c0008000000000', 'Cape Howl: entity 4 walk-in script 4 shortened to its end position'),
        (0x0696, '420089017effc00080420100', '2589017effc0008000000000', 'Cape Howl: entity 5 walk-in script 4 shortened to its end position'),
        (0x07F6, '4200d8010d00c00080420100', '25d8010d00c0008000000000', 'Cape Howl: entity 6 walk-in script 4 shortened to its end position'),
        (0x0F73, '090d2a', '017210', 'Cape Howl post-battle (entrance 4): white screen -> straight to Kid rename; nothing skipped touches music or anything that survives the room change'),
        (0x10B3, '023004020040c410', '0c0c0c0c0c013f11', 'Cape Howl Kid refused (entrance 3): after Leena/Poshul are added: skip Kid walking away -> FE41 check'),
        (0x10C7, '090d27', '013f11', 'Cape Howl Kid refused (entrance 3): every path meets here (1092 jumps straight here, skipping 10B3) - skip camera, Kid walking away, 450-frame wait, dialogue -> FE41 check'),
        (0x1148, '0230040200405c11', '0c0c0c0c0c010612', 'Cape Howl Kid refused (entrance 3): after FE41: skip goodbyes/turns/fade -> room change to map 32'),
        (0x11AF, 'fe0c0180', '0c010612', 'Cape Howl Kid refused (entrance 3): no-FE41 path: skip turns/fade -> room change to map 32'),
        (0x03D8, 'c100fb3b80c10125c9047300c00080305187820ffbbc823c8080c4fb0d', 'c100fb3b80c1012533ff1800c00080305187820ffb04820d0000000000', 'Cape Howl: Kid cliff setup (party script 10, only run by 0DC7; original hides it behind a white fade) - same settings, but placed on her battle spot at normal size, no cliff pose wait'),
        (0x03F5, '47013d0383802d0a803c8180c4fbb70010803c828007082407052e07062b9301c600018000805c00c0fe27004b00e000805c0f3c8480c4fb25c0fe2700c000809300470007052f07062c070d261210040210043c004353041710040145043304fecc043c8680c4fb2d0f803c01802d0880c0fb2d0f80fe0701305880cbfe07000d', '3d038380b7001080820ffb0482070d262533ff1800c00080930047003304fe3c01802d0880c0fb2d0f80fe0701305880fe07000d0000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000', 'Cape Howl: Kid entrance subroutine (only run by 0DF5) - size set straight to normal 0x204 (no entity-8 shrink), placed on her battle spot (-205,24) so script 12 walk is zero-length; stand/C0/facing/FE07 in original order'),
    ],
    # Opassa Beach with Leena (map 56): trigger -> choice 1 -> choice 2 -> FMV
    # (movie 4 is already skipped to map 57). Everything the scene changes
    # outside this room still runs: lineup save/restore (B2), var[0082] and
    # var[0086] story bits, music stop, ambient volume.
    536: [
        (0x17C8, '088064', '01d417', 'Opassa beach: trigger -> skip Serge walk and waits; keep lineup save, dialog setup + face, var[0082] story bit'),
        (0x17F3, '098c6c', '011518', 'Opassa beach: (character in party) skip to the shared part'),
        (0x1815, '080065110a042d1480088065088c6d420017fffdfec0008042', '2517fffdfec0008030c8886200803280008000800880018619', 'Opassa beach: place her where her walk ends (25, floor) with its final facing, then straight to choice 1'),
        (0x1995, '09806a', '01cb19', 'Opassa beach: choice 1 answer 2 -> skip to the shared part'),
        (0x19AD, '09806b', '01c219', 'Opassa beach: choice 1 answer 3 -> keep its var[0086] bit'),
        (0x19CB, '2d5a80', '01e619', 'Opassa beach: straight to choice 2 ("I wonder what to make of this day...?")'),
        (0x1A2C, '2d2880fe1d8c8000802d328008006bfe35000080e0a10000e20980672d788008006c62f08050', '88ff80fe220180b4800080fe220280b4800080fe220380b4800080fe220480b480008001031b', 'Opassa beach: after choice 2 (its var[0086] bit already ran): stop music, final ambient volume, -> lineup restore + movie 4 (skipped to map 57)'),
    ],
    # Serge waking up on Opassa Beach (map 57) after movie 4. Serge keeps
    # FE07 01 (+0x270 bit 0x2000) from his script 28 in the original, so that
    # script is shortened rather than skipped.
    539: [
        (0x0189, 'c60100', '01d201', 'Opassa (map 57) wake-up: skip sounds/fades/waits'),
        (0x01D2, '6200800080008000801d82e0020000e22d4680fe22018064807f80fe22028064807f80fe22038064807f80fe22048064807f8062008000800080008000806802800080008000', '36010ffe22018064807f80fe22028064807f80fe22038064807f80fe22048064807f806802800080008000800a8009017c09017e0905653600056c18805e0000800c0c018202', 'Opassa (map 57) wake-up: visibility, final ambient volume, quick fade-in, Serge script 28 (shortened) + 30, villager script 5 (shortened: pup script, teleport, hide), SCENARIO 24, camera back -> lineup restore, controls on'),
        (0x0704, '3c8a80c4fb0804652d0a803c04802d0880c0012d3280fe070130008200', '2702800804653c04802d0880c0012d3280fe0701300082000000000000', 'Serge script 28 (only used by the two wake-up scenes): keep what lasts, in the original order and timing - op27 end value (+0x20 = 2, the end of script 27 countdown), start entity 4 script 5, standing anim, C0 01, WAIT(50), FE07 01, final facing. Without the WAIT, FE07 ran mid-transition and broke his walk facing (+0x24E)'),
        (0x12DF, 'fe490000e0fcc02d2880fe32e04b0000e2fe3504fc802d1e80fe323c04802d1480e04c0000e22d14803c09803064802d3280080664cacb4200ee02bffcc000804201340100', '08066425ee02bffcc0008034010000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000', 'villager script 5 (only RUN from the wake-up scene): start the pup script, teleport to where his walk ends, hide him (34 01)'),
        (0x136A, '2d28803000802d148011140400', '34013600061114040000000000', 'pup script 4 (only called by the villager script above): hide him now (34 01, 36 00 06), then var[0414] = true like the original'),
    ],
    # Opening dream, top of the teleporter (map 26). The generator's skip from
    # 04C1 straight to the movie left the room the same frame the trigger was
    # touched, and Serge's room (map 31) then froze on a black screen while
    # loading (sound/disc wait). This keeps Serge's walk to the door, the camera
    # and FE22 (sound volume) like the earlier build that worked, and skips only
    # the waits and the heartbeat loop.
    # Dream arrival (map 26): each party member's UPDATE drops them from the sky,
    # kneels in pose 132 and fades in (Dakota: 'Kid kneeling down before the
    # 2nd FMV'). Character animation only, so it goes; the end state is kept.
    446: [
        (0x0345, '2d0a80', '014904', 'Kid scene: skip to B2 00 (restores the party lineup), then the regroup'),
        (0x04C1, '2d1e80', '01c404', 'teleporter: skip 30-frame wait'),
        (0x04DA, '2d7880', '015805', 'teleporter: skip heartbeats, go to the (skipped) FMV'),
        (0x0095, '5ffbbf00fbbf012d3c8047013d01018048fb0204040406042602040404983a202d1e803400fe0ffb008a3f0002040404d007203f0134013f00020404040000203f013400d3656c763325020404040000803c8480c60043810580c600448106802d1480020004800043120159170004a1fb0004000400042d008001f800fe4500fb93002d3c80fe0ffb50803d01038047003c01802d0880c0fb',
         '5ffbbf00fbbf0147013d01018048fb0204040406043400fe0ffb008ad3656c76332502040404000080c60043810580c600448106803400100004800040a1fb000400040004fe4500fb9300fe0ffb50803d01038047003c01802d0880c0fb0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c',
         'dream arrival, party slot 1 (Serge): no sky drop, kneel (pose 132), fade-in loop or waits - straight to the spot from op48, colour var = 128 + one CHARACTER_RGB, final flags/walk anim, pose 1, release; the sound commands stay: D3/9C el.., and the C6 sounds of Serge on channels 5/6, which replace the beam loop map 23 starts on those channels (without them it played forever)'),
        (0x0198, 'bf00fbbf012d3c8047013d01018048fb0a040c040e04260a040c04983a202d28803400fe0ffb008a3f000a040c04d007203f0134013f000a040c040000203f013400250a040c040000803c84802d0a80020804800043020259170804a1fb0804080408042d008001e801fe4500fb93002d3c80fe0ffb50803d01038047003c01802d0880c0fb',
         'bf00fbbf0147013d01018048fb0a040c040e043400fe0ffb008a250a040c040000803400100804800040a1fb080408040804fe4500fb9300fe0ffb50803d01038047003c01802d0880c0fb0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c',
         'dream arrival, party slot 2: no sky drop, kneel (pose 132), fade-in loop or waits - straight to the spot from op48, colour var = 128 + one CHARACTER_RGB, final flags/walk anim, pose 1, release; the sound commands stay: D3/9C el.., and the C6 sounds of Serge on channels 5/6, which replace the beam loop map 23 starts on those channels (without them it played forever)'),
        (0x0260, 'bf00fbbf012d3c8047013d01018048fb1204140416042612041404983a202d32803400fe0ffb008a3f0012041404d007203f0134013f00120414040000203f01340025120414040000803c84809c656c30319c656c30329c656c3033021004800043d60259171004a1fb1004100410042d008001bc02fe4500fb93002d3c80fe0ffb50803d01038047003c01802d0880c0fb',
         'bf00fbbf0147013d01018048fb1204140416043400fe0ffb008a25120414040000809c656c30319c656c30329c656c30333400101004800040a1fb100410041004fe4500fb9300fe0ffb50803d01038047003c01802d0880c0fb0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c0c',
         'dream arrival, party slot 3 (Kid; its end still sets var[0418], which starts the Kid scene): no sky drop, kneel (pose 132), fade-in loop or waits - straight to the spot from op48, colour var = 128 + one CHARACTER_RGB, final flags/walk anim, pose 1, release; the sound commands stay: D3/9C el.., and the C6 sounds of Serge on channels 5/6, which replace the beam loop map 23 starts on those channels (without them it played forever)'),
    ],
    # Radius event, Arni (map 29): talk to Serge's mom -> straight to the
    # Radius fight -> rename + party screens as normal -> SCENARIO_FLAG 116.
    # (Earlier version also skipped the rename/party screens and was tested in
    # play; this one follows the recruitment rule in csr/events.py.)
    455: [
        # before the recruitment
        (0x047F, '2c3301052e80cb2d0a8086', '2c86008601fe6b00014605', 'Radius: talk -> battle; keep DISABLE_CONTROLS, the party regroup (86) and FE6B 00, skip mom, flashback room 49, Radius entrance'),
        (0x0570, '88ff80fe1d00800080881980fe1d00', '88ff80881780fe1d00800080' + '01ca05',
         'Radius: skip post-fight scene; stop battle music, start song 23 like the real scene, '
         'then land on ADD_CHARACTER_TO_PARTY'),
        # 05CA-05E6 runs as normal: Radius joins, rename screen, party screen,
        # then hides the NPC Radius if he is in the party.
        # after the recruitment (two paths: Radius kept in party / swapped out)
        (0x05E7, '2d1e80fe1d1e8000802d3280880480', 'fe1d1e800080880480360108013206',
         'Radius in party: skip waits + last dialogue; keep fade, PLAY_SONG(4), visibility -> SCENARIO_FLAG = 116'),
        (0x061A, '2d1e80fe1d1e8000802d3280880480', 'fe1d1e800080880480360108012f06',
         'Radius not in party: skip waits; keep fade, PLAY_SONG(4), visibility, his exit script'),
    ],
}

# Rooms/entities the CSR must not touch at all (no text removal, no skips,
# no movie changes in their scripts) - speedrun tricks depend on them.
#   818 (map 150, Viper Manor grounds): entities 5 (door guard), 6 and 7
#   (roaming guards) - "Guard Skip" uses their text boxes and timing.
UNTOUCHED = {
    818: {5, 6, 7},
    869: {5},       # map 167, Viper Manor vault guards: the password exchange stays original
    830: {4},       # map 154, Karsh by the gauntlet chest: all 20 text boxes stay original (speedrun spirit)
}

# Rooms the CSR leaves completely alone (no skips, text, movies or choice trims).
#   818: map 150, Viper Manor grounds (Guard Skip) - Dakota's call, whole screen.
OFF_ROOMS = {818}

# Skips that dip the screen to black and back (about 1/3 s each way) so the
# player can see a scene was skipped - only where nothing else shows it
# (map 224 shrine: without it the scene just silently ends). Offsets are the
# generated skip's start ("cutscene XXXX->YYYY" in the build); set per room
# in csr/editor_patches.json as "fade": {"1040": {"070B": "out", "0729": "in"}}
# ("both" = dip and come back within one skip; a plain list means "both").
FADE = {}

DISABLED = {
    818: {0x04A2},   # map 150 door (entity 9): keep the unlock sound, 1 s pause and open sound
    878: {0x045B},   # Viper lab trap: keep the 120-frame wait so the party fall script finishes (they stand up)
    827: {0x025D, 0x02A7, 0x02DE},   # map 153 statue: original turning speed (20-frame pauses) and the original wall-opening animation
    842: {0x07AD},   # map 158 elevator (entity 8 s6): keep its original descent, sounds and lighting
    # example: 434: {0x0218},
}


# ---------------------------------------------------------------------------
# Patches made with the scene editor (python -m csr.editor) live in
# csr/editor_patches.json and are merged in here, so the editor never has to
# rewrite this file. Same meaning as above; offsets are hex strings.
#   {"hand": {"863": [["011D", "<orig hex>", "<new hex>", "note"]]},
#    "disabled": {"842": ["07AD"]}, "untouched": {"830": [4]}, "off_rooms": [818]}
def _merge_editor_patches():
    import json, os
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'editor_patches.json')
    if not os.path.exists(path):
        return
    ed = json.load(open(path))
    for f, lst in ed.get('hand', {}).items():
        cur = HAND.setdefault(int(f), [])
        mine = {int(o, 16) for o, *_ in lst}
        cur[:] = [x for x in cur if x[0] not in mine]      # an editor patch replaces a hand patch at the same offset
        cur.extend((int(o, 16), a, b, 'editor: ' + n) for o, a, b, n in lst)
    for f, offs in ed.get('disabled', {}).items():
        DISABLED.setdefault(int(f), set()).update(int(o, 16) for o in offs)
    for f, ents in ed.get('untouched', {}).items():
        UNTOUCHED.setdefault(int(f), set()).update(ents)
    OFF_ROOMS.update(ed.get('off_rooms', []))
    for f, offs in ed.get('fade', {}).items():
        if isinstance(offs, list):
            offs = {o: 'both' for o in offs}
        FADE.setdefault(int(f), {}).update({int(o, 16): m for o, m in offs.items()})


_merge_editor_patches()
