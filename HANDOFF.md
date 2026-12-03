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

## Mining round 4 (2026-12-03, east-wall siege)
- X clamp decoded (bank3 838A): L841A clears 2/3 when X_hi == LD418 Y
  (room-max-1 from (0) bank-2 data); west clamp clears all at 4<0.
- Screen-edge transition (8449): 48 >=  or < 0 with 7.7 -> C=08
  (845A; C=09 vertical room / C=0B vertical region via F/1).
- Scroll (48) advances via 8437 only when collision probe LD3AC passes;
  probe (D3AC bank7: pt = screen + offset) reads block solidity via E979.
- Input dispatch (8723): &0 -> 892B (B = whip, state 04), &0 ->
  88D9 (A = jump: /data/data/com.termux/files/usr/bin/sh446=1, state 02). (Earlier A/B attributions corrected.)
- /data/data/com.termux/files/usr/bin/sh02C RAM-map values: 00 lives-trig 01 lives 02 loading 03 none 04 day/night
  05 fade 06 black 07 fade-in 08 horiz-room 09 vert-room 0A horiz-region
  0B vert-region. /data/data/com.termux/files/usr/bin/sh053-54 Simon room X, /data/data/com.termux/files/usr/bin/sh348 Simon screen X (=obj0 prop4),
  /data/data/com.termux/files/usr/bin/sh3D8 Simon state, /data/data/com.termux/files/usr/bin/sh446 jump-rising, /data/data/com.termux/files/usr/bin/sh748 mode (08 title, 05 game).
- East wall (X=0300, screen ; symmetric west 7): tall solid (house/fence
  tiles NT0c24-28/NT1c0-7) blocks probe at all reachable heights; jump1
  advanced scroll E->, jump2 ->, jump3 stuck at . Whip x3 fires
  (892B) but breaks nothing; kneel (st 03) + kneel-whip OK, Up/Down/Select/B
  dead, Up-alone no door. OPEN gameplay question (fence may need event/item).
- Only 1 NPC in town (slot7 ai=E at screen 0). Talk control untested.
- Tooling: work/cv2-zp.py (zp-scan, NOTE: 3-byte absolute ops with low byte
  match are false positives), work/cv2-abs.py, cv2-bytes.py, cv2-snapslice.py,
  cv2-simon.py, cv2-frameslice.py, cv2-dstbank.py (bank of edge dst),
  cv2-view2.py/cv2-nt*.py (ASCII NT renders), cv2-pc.py (snap PCs).

## Mining round 5 (2026-12-03, password entry)
- C4AF gate corrected: Start path needs  EVEN (bne on odd), not odd.
- Title menu C328: 3 option (Select toggles), Start -> C390: 3==0 fade/new
  game (8=/data/data/com.termux/files/usr/bin/shF), else password editor (9 advances to AAA2 bank4).
- Password editor mined: AAA2 stub + AB0C handler (/data/data/com.termux/files/usr/bin/sh4EF cursor, /data/data/com.termux/files/usr/bin/sh4F1//data/data/com.termux/files/usr/bin/sh4F4
  letters via ABA3/ABF9/ABBD cursor-pos; A=LAB67 confirm, B=LAB3F place /
  4/5 LR, dirs move cursor). Valid-password crafting parked (needs
  checksum RE in ABBD subtree or external password).
- Mode var /data/data/com.termux/files/usr/bin/sh748 (00 boot/08 title+menu/05 game); /data/data/com.termux/files/usr/bin/sh119 auto-08 (not an opt).
- Tentries now ~ b0:106+ b1:26+3 b3:46+31 b4:4+2 b7:299+30 (842F/842C/87A2/
  87BD/8886/88A7/D42D/D436/D453...). 9/9 + ROM-PARITY-OK (91ed0db).

## Eng twin BLOCKED (2026-12-03, newintro hangs in tracer)
- Eng ROM (newintro feature) spins bank0  to fr182 (NMI on), then bank6
  011 (NMI OFF via 000=/data/data/com.termux/files/usr/bin/sh0) and never returns: 80A0 loop waits B.0
  (only set B=1 in  PPU-synced region), 816D polls STALE  (no pad
  reads in bank6: no 016 access), NMI dead so 0/1 frozen.
- Early Starts (fr250/400) do not unstick. 20k-frame run launched to rule out
  a merely-long intro. If still stuck: tracer PPU/pad fidelity gap OR hack
  bug; eng mining needs intro bypass (no savestates) or lift-side pad model.
- Eng disasm stays unseeded (b1 19.2/b3 21.8/b5 3.3/b6 8.7/b7 55.9) until then.

## Mesen harness + eng-twin verdict (2026-12-03)
- Harness: tools/mesen/mesen-run.cjs (node) + README. Boots a ROM in
  work/mesen-wasm/mesen.js (libretro shim, source work/mesen-wasm-frontend.cpp),
  expands run-list tapes (fr mask, first line = initial state, mask bits ==
  mesen_setpad bits: A=01 B=02 Sel=04 Start=08 Up=10 Dn=20 L=40 R=80), steps
  N frames, dumps RAM probes + framebuffer hashes + RAM snaps (+JSON).
  Limits: 2KB RAM + framebuffer + audio + savestates only (no VRAM, no CPU
  PC, no mapper state). In-repo, reusable for stage-5 A/B. First job done.
- Eng verdict (Mesen as independent HW oracle, agrees with cv2trace): the
  newintro turns NMI OFF (STA $2000=0 at eng-bank6 $800E) and runs a
  hand-rolled $2002-poll cinematic reading script bytes from CHR via
  $2006/$2007 ($A2B6; ptr $56/$57; byte->$7A; $80D0 dispatches: BMI
  extended, else $8176 text render). Tracer parks at nmis=182 for the same
  reason (NMI-wall-indexed) -- NOT a tracer fidelity gap.
- Skip path decoded (eng bank6): $816D checks $F5 & $30. $F5 holds GAME
  bits (bit-reversed vs tape), so mask $30 = tape Start/Select, NOT tape
  Up/Down. On match it unwinds the whole intro (LDX $7D/TXS/RTS, $7D saved
  at $80B7 entry) back to the boot continuation (STA $2000/$2001, JSR $ECD7
  trampoline) -- which REPLAYS the intro. Mesen proof: Start@300 ($F5=$10
  observed) -> black screen ~180f -> intro restarts from boot state ($7E=0,
  same hash sequence, $53 climbs 0->143 again). Start@1500 (in $748=FF
  phase) also restarts. Up/Down taps ignored (game-bit mismatch).
- 100k zero-input run: screen alive all the way (19455 hash changes),
  $748 00->FF at f1110, $53 parks at 143 (~f900+), title ($748=08) NEVER
  reached. Reference [+Map] prepatch build (downloads dir, reference-only,
  never enters pipeline) plays a FRAME-HASH-IDENTICAL intro, so this is
  config-independent hack behavior, not an MMC1-build bug.
- OPEN (eng mining): the real intro exit (if any) is still unknown --
  candidates are a script opcode in the $A2B6 stream or an input outside
  $816D's mask. Eng mining does NOT need the exit: the intro itself
  executes (mine eng/*.edge into tentries-cv-eng for bank6 coverage);
  title/game reachability stays open. Pad polling IS alive during the
  intro (fixed-bank callers: a held Up tracked in $F1/$F3/$F5), so
  input-gated exits remain testable with correctly-mapped buttons.

## Eng twin seeded (2026-12-03, cv2-disasm b9401c1)
- Fresh-mined ALL eng edges (58M recs, diag+early+wait+play+w2000+w8081+
  long20k) into a clean dir: ONLY diag.edge contributed (4 bank0 + 8269 +
  10 bank7); every other trace adds +0 (same intro paths, deterministic).
  Of the 15 eng-fired entries, 12 are already in the base set (shared boot
  code); only 3 are eng-new: 8269 (bank6 intro loop) + C1B4/C45C (bank7).
- work/tentries-eng/ was base-seeded + eng-mined (intro-only traces cannot
  fire gameplay entries). tentries-cv-eng/ = that set (base entries are
  PROVISIONAL for eng where the translation shifted bytes; parity is the
  validator, and eng gameplay traces will confirm them once the intro
  exit is found). Seeded rebuild: 9/9 PARITY-OK + ROM-PARITY-OK (b0 19.0
  b1 20.8 b3 23.7 b4 10.8 b5 3.3 b6 8.7 b7 61.9). info-cv-eng/ regen committed.
- NEXT: intro-exit hunt (script-opcode vs outside-mask input) for eng
  title/game reachability; then base gameplay mining (east block, NPC
  talk, death paths, mansions) and tracer->lift port per plan.
