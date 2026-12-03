# CV2 RE notes (from DataCrystal RAM map, read-only)

Modes ($0018): 00 reset, 01 title, 03 title-starts-game, 04 lives,
05 game, 06 life-loss, 07 game-over, 08 title-menu, 09/0A ending.
Transitions ($002C): lives display, loading, day/night dialog,
fades, horizontal/vertical room + region transitions.
Region ($0030): town/mansion/woods/graveyard/mountains/ruins.

Objects table $0300: stride 0x18 per property, index = object.
0 Simon, 1 whip, 2 whip tip, 3-5 sub-weapons, 6-14+ NPC/enemy/pickup.
Simon state ($0300+12*0x18): standing/walking/jumping/crouching/
attacking/stairs/death substates; X pos $0053-54, speed $006C-6D.
HP $0080 (starts $30), lives $0031, hearts $0048-49, exp $0046-47.
Dialog box engine: letter X/Y $0077-78, timer $007B, ID $007C.
Pad: held $00F1, tapped $00F3. Scroll $00FC-00FD.
Sound regs $00A1-$00AF/$0124-25/$0150-51 (note pointers/envelopes).

Open questions: dispatch-table shapes (cf. NG LC195 / Z2 DTAB),
bank-switch call sites, day/night timer addrs, password encode
layout, text-bank format (for twin-variant text diffing later).
