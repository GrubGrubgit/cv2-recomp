# CV2 HANDOFF -- state + plan

## State 2026-12-03
- Repos created + scaffolded (cv2-disasm pushed 5f27d15, this repo next).
- Disasm: base + eng twin ROM-PARITY-OK unseeded (b7 ~56-59%,
  ind-jmp=0 everywhere, MMC1 static writes present).
- Canonical variant generated ourselves from bisqwit patcher
  (2.12.1.1/NTSC/EN/MMC1/MAP-off/SRAM-off); prepatch zip retired.
- Ground truth: DataCrystal CV2 RAM map (modes, objects $0300,
  Simon/enemy state). No ROM map, no text table, no public disasm.

## Plan (stages)
0. DONE: repos, ROMs, disasm scaffold, first parity.
1. Disasm mining: harvest/tracer-driven tentries (dispatch tables,
   fixed-bank targets), banks 0-6 coverage, variant twin mining.
2. Tracer port: ngtrace.c -> cv2trace (MMC1 model carries over;
   NMI C046/pad path per CV2 vectors).
3. Lift pilot: port lift.py/runtime.h/mkpilot (switchable window +
   fixed bank 7, same shape as NG/Z2).
4. Tapes: boot/start/gameplay; engine smoke traps=0.
5. A/B full-compare vs tracer to 1:1 parity (damageless-style runs
   + damage/death coverage family, same as NG program).

## Mining round 1 (2026-12-03, gameplay reached)
- Pad path decoded: $4016 serial, game bit-reversed (A=$80..Right=$01);
  $F1 held, $F3/$F5 tapped; C464 gate, C46F edge detect, C48D strobe+read.
- Tracer arg order is strict sequential (MAXM,-w,-e,-r,-s,TAPE); `-w` needs
  0x prefix; first tape line is the INITIAL state (pad held from boot).
- Title Start gate: C4AF needs Start-tapped + $FD==0 + $FF odd ($FF toggles
  on $FD wrap ~every 440-650 title frames). Tape: release, Start@900,
  Start@1050 -> mode 08 menu -> 0F fade -> 05 game (lives 03 hp $30).
- Tape: cv2_title_start_walk.tape (menu entry + hold Right@1300; Simon walks
  to X=0300 and parks; no damage taken).
- Dispatches found: C5D6 mode-dispatch (JMP ($00xx) via SRAM $D1xx vectors)
  with targets CC24/CDD5/8970/C1FF/C3C2/C328...; 9E9D object dispatch
  (bank0 $9xxx handlers: 9D8D/9D64/995F/...). Window banks 0/1/2/3/4 live.
- Tentries seeded from trace (ty3 dsts + unmatched RTS, count>=2):
  b0:42 b1:13 b3:14 b4:4 b7:95. Coverage: b0 17.4 b1 16.1 b3 13.9
  b4 9.3 b7 63.0. Banks 2/5/6 still dark (data or unreached).

## Mining round 2 (2026-12-03, button probes merged)
- Attack/jump/button/menu/start probes: A=whip (slot AI=0C), east block
  X=0300 (programmed clamp), west X=0000, Up/Down/Select do not pass it.
- Tentries merged (ty3>=2): b0:43 b1:17 b3:25 b4:4 b7:123.
  cv2-disasm 84c717e (+a37aa45 info regen). 9/9 + ROM-PARITY-OK both.

## Mining round 3 (2026-12-03, night run)
- 12k idle run (t_night): night falls ~hr18 (/data/data/com.termux/files/usr/bin/sh082 00->01, type 04), but
  Jova town spawns no enemies; hp untouched; area /data/data/com.termux/files/usr/bin/sh300=03, region /data/data/com.termux/files/usr/bin/sh030=00.
- night.edge censused (19.5M recs, 375 distinct): merged ty3>=2 + ty4>=5
  (ty4 dsts are executed RTS landings = code by definition; safe entries).
  b0:106 b1:26 b3:46 b4:4 b7:299. Coverage: b0 17.7 b1 16.7 b3 15.7
  b4 9.3 b7 64.3. cv2-disasm 1d7d22d. 9/9 + ROM-PARITY-OK.
- Miner committed as tools/re/mine_edges.py (idempotent, +0 rerun verified).
- Banks 2/5/6 still dark. East X=0300 block unresolved (C writers:
  b1 92E9, b3 848E/87F9/881A, b4 ADAF,
  b7 C237/C2AA/CE9F/CF0E/D000/D121/D7DD).
