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
- 12k idle run (t_night): night falls ~hr18 ($082 00->01, type 04), but
  Jova town spawns no enemies; hp untouched; area $300=03, region $030=00.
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
  88D9 (A = jump: $446=1, state 02). (Earlier A/B attributions corrected.)
- $02C RAM-map values: 00 lives-trig 01 lives 02 loading 03 none 04 day/night
  05 fade 06 black 07 fade-in 08 horiz-room 09 vert-room 0A horiz-region
  0B vert-region. $053-54 Simon room X, $348 Simon screen X (=obj0 prop4),
  $3D8 Simon state, $446 jump-rising, $748 scratch (08 title, 05 game; NOT mode -- see correction below).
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
  game (8=$F), else password editor (9 advances to AAA2 bank4).
- Password editor mined: AAA2 stub + AB0C handler ($4EF cursor, $4F1/$4F4
  letters via ABA3/ABF9/ABBD cursor-pos; A=LAB67 confirm, B=LAB3F place /
  4/5 LR, dirs move cursor). Valid-password crafting parked (needs
  checksum RE in ABBD subtree or external password).
- Mode var $748 (00 boot/08 title+menu/05 game); $119 auto-08 (not an opt). CORRECTED: real mode var is $0018 (00 boot/01 password/08 title/05 game); $748 is $0700-page scratch (see correction section).
- Tentries now ~ b0:106+ b1:26+3 b3:46+31 b4:4+2 b7:299+30 (842F/842C/87A2/
  87BD/8886/88A7/D42D/D436/D453...). 9/9 + ROM-PARITY-OK (91ed0db).

## Eng twin BLOCKED (2026-12-03, newintro hangs in tracer)
- Eng ROM (newintro feature) runs with NMI on to fr182, then bank6 $8011 kills NMI (STA $2000=0) and never returns: the $80A0 loop waits on a PPU-synced bit that never arrives, $816D polls stale pad RAM (no $4016 reads in bank6), NMI dead so pad RAM frozen. (Early theory; corrected + superseded by the Mesen verdict below. NOTE: repaired 2026-12-03 after shell-expansion garbled the $addr tokens.)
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

## Mode-var correction (2026-12-03, talk-hunt instrumentation)
- $0018 is the real mode var (00 boot / 01 password / 08 title / 05 game; proven by title->game diff where ONLY $0018+$0748 matched 08->05, then $0018 stayed 05 through the freeze). Earlier notes calling $748 the mode var are corrected.
- $748 is $0700-page scratch (05 gameplay / 00 item-menu-or-interaction / FF pause; semantics still open), accessed via indexed xx 00 07 in prg4 (A412...) and prg7 (C7B5...F758) -- static scan for 48 07 finds nothing. Eng-verdict $748 observations (00->FF at f1110, FF phase, 08 never reached) are values of this scratch byte, not mode transitions.

## Mining round 6 (2026-12-03, stop/Up variants)
- Tapes talk6/talk7 (+stop/Up variants): bank3 876A (walk-resume) + bank7 D4B3 (kneel/probe at wall) mined. cv2-disasm 34b4bba. 9/9 + ROM-PARITY-OK.

## Mining round 7 (2026-12-03, talk5/talk8/talk13)
- talk5 (leftward Up walk): bank1 8F5F + bank7 DE74/E013 (villager AI).
- talk8 (button mash -> Start@2420 opens PAUSE): 40 new bank7 Fxxx entries (EFAA EFB5 EFB8 EFCB F001 F04F F0CF F182 F189 F18E F1CB F1D0 F1D6 F1D9 F1ED F2ED F30A F30F F316 F32F F33A F33F F342 F345 F36A F36D F396 F3A5 F3A8 F3AD F3C2 F3D1 F3D4 F3D9 F5D3 F617 F62A F62E F79A F79D) firing every frame while paused.
- talk13 (night walk, night falls ~f7500, $82 00->01): bank1 +9 (86A2 883F 8F8C 8F94 8F99 8F9E 8FA1 8FA4 8FA7), bank3 +6 (84F8 8501 8658 8662 866B 866E), bank7 +13 (C671 C677 C67D C682 D381 D388 D38D D390 D39D D3AB DCCF DEB6 E02D).
- cv2-disasm 8fbbf47. 9/9 + ROM-PARITY-OK.

## Talk hunt (OPEN, 2026-12-03, 8+ tracer runs, traps=0)
- No dialog in any run (bank4 dialog engine never fires, $7C stays 00 except talk13 $7C=$27 ~f7000 which is night-spawn state, not dialog).
- Geometry mapped: wall NPC (ai=$2E) world X~0x2C0 (12px right of X=0x2B4 stop point); day villagers ai=$35. Contact + Up/A/B/Select/Down/facing/standing/walking, dense 5-8px Up sweeps through the NPC, night walk -- all fail.
- Freeze bisected (talk6/7/8/11): A-jump landing adjacent to NPC (X=0x2B4) flips m748 05->00 + bumps NPC Ycam F2->E8; Up-only (talk10) and long standstill (talk9) innocent; B-whip innocent (talk7). Simon still walks after (talk11) unless menus opened.
- Movement lock = OPEN MENUS eating inputs: Select opens item/status menu, Start opens pause (Fxxx code every frame, m748=FF). Tapes never closed them. Menu-close (re-press) untested.
- $7B=05/$7C=$27 set ~f7000 pre-night: likely night enemy-spawn prep, NOT dialog (unverified).
- NEXT: menu-close test (Select/Start re-press after open); night-enemy contact (walk far at night -- enemies should spawn, death path); then east exit / death / mansions per plan, tracer->lift port.

## Pause exit found: DOWN closes pause (2026-12-03, menuclose tapes)
- menuclose.tape (pause via Start@2420, then Start@2600 + Select taps + walk): Start re-press and Select do NOT close pause (m748 stays FF to 5000; Simon still drifts to the X=0300 clamp on held Right while paused, s348 80->96->d8). +3 bank7 entries (F485/F54D/F550) from the long pause dwell -- cv2-disasm af83af7, 9/9 + ROM-PARITY-OK.
- menuclose2.tape (pause via Start@2420, then B@2600 / A@2800 / Select@3000 / Start@3200 / Up@3400 / Down@3600, walk@4000): B/A/Select/Start/Up all ignored; Down@3600 exits pause (m748 FF->00 by 3650, $18 stays 05), Right@4000 walks 02B4->0300 clamp. Pause exit = DOWN, isolated cleanly (+0 new entries; resume path already mined).
- Post-pause m748=00 is walkable gameplay (same as post-freeze 00); 05-vs-00 semantics still open. Pause code executes in the bank-0 window (final PC=$96CD bank=0 in both runs) but adds no bank0 JMP-ind entries.
- NEXT: Select item-menu open/close mapping; night-enemy contact (death path); east exit / mansions; tracer->lift port.

## Pause model corrected: A -Start-> B -Down-> exit (2026-12-03, pausesb + kneel/repause/selectmenu)
- CORRECTION to the menuclose2 note: Down does NOT close pause by itself. Full model (pausesb.tape, isolated): Start@2420 opens screen A (700-pattern 225c/225e/2640, m748=FF); Start@2600 toggles screen A->B (3f/10/50/61/102 pattern, still FF); Down@2800 on screen B exits (m748=00, gameplay 700-pattern). Down on screen A only moves the cursor (5c->bc family, no exit). Round 9 mines the toggle edge b7 EF66 (pausesb +0 elsewhere) -- cv2-disasm 7ba27ea, 9/9 + ROM-PARITY-OK.
- Start re-pauses from post-pause-00 (pausesb Start@3000: 00->FF screen A). But Start from post-KNEEL-00 does nothing full (kneelstart Start@3000: 700-page switches to an A-like pattern 265e/2240/2242 yet m748 stays 00). m748=00 is two hidden states: post-pause-00 (700-pattern 2080..ad77, Start works) vs post-kneel-00 (700-pattern 2704f3.., Start partial). m748=05->00 triggers on any kneel (kneeltest far from NPC at X=00FE, st 01->03->00, m748 never returns to 05 on stand/walk); the old A-jump 05->00 freeze is the same pose phenomenon, NOT NPC contact. Kneel/selectmenu Down also jumps s348 screen-X (a2->d6) -- pose effect.
- Pause does NOT freeze Simon: held Right walks east during pause (repause 02B4->0300 clamp, st=01; menuclose same). Select in gameplay opens nothing observable (selectmenu Select@2500/@2700: no m748/700 change); Select/Start/Up taps inside pause-A: no exit (only cursor/page effects).
- NEXT: west-walk exit attempt (talk12 extended); night-enemy contact outside town (death path); east exit / mansions; tracer->lift port.

## Talk hunt COLD + Jova cage mapped (2026-12-03, talkdense/talk35/talksel/combo/jumpup/jumpupsweep/kneelsweep/eastjump/eastrun/westwalk)
- No Up-transition tile in Jova: 4px Up sweep full town (upsweep, $0458 watch) + jump+Up at wall (jumpup, 54 cycles) + running jump+Up full town (jumpupsweep) = zero $0458 writes. No kneel-transition: full-town kneel sweep (Down-only windows, st=03 confirmed) = zero transitions. West = hard clamp X=0000 (spawn edge, westwalk 8000f). East = hard clamp X=0300 (standing/running jumps cap, scroll frozen).
- Talk-via-Up DEAD: dense 4px step+Up x60 through wall NPC (talkdense, X 0300->0238) + 20x Up chase of $35 villager (talk35) + all-buttons combo at wall (combo) = zero dialog signs ($7C=00, no $0458, no transition, VRAM only scroll/pause churn). Up-HELD = stair check (87A2, needs tile 03); Up-TAP has NO handler in input dispatch (8723: only $F5&$40 whip, &$80 jump). Talk is NOT Up.
- Select-near-NPC also nothing (talksel, 20x Select chasing $35). Select in gameplay = no-op (m748 stays 05).
- Zone spawns: slot6 ai=$35 mid-town (despawns ~X=012A), slot7 ai=$2E east (persists). $35 = walking villager (DE74/E013 locomotion, NOT dialog). pass1-4 mined password UI instead (below).
- NEXT: password path (validator AE5E found: sum $0520-26 vs stored + bounds, accept -> $AA=1/$04F5=$C0/$04EF=5 game start; decoder AFA6/AF94/B205/B0DA unmined; confirm = AAA2 word[3] via Start-wait, needs $04EF 2->3 path). Craft valid-checksum password -> mid-game state -> mansions/enemies/death. Talk stays OPEN (untried: facing-gated, item-gated, night-gated).

## Mining round 10 (2026-12-03, password UI + sweep bulk)
- pass1-4 (title Select->Start->editor $19=5, 16x A-place letters into $0540, nav Direct Up/Down/Left/Right): b0 +5 (9E54/5D/66/73/7A), b4 +7 (AB2D/36/3C/49/4C/C2/04). Letters place but Start-confirm does nothing (confirm path unmined). Editor cursor nav mapped ($04F2 row/$04F3 col/$04F4=10*row+col, row3 = 8 cols 30-37; cells 38/39 unreachable by Right).
- combo (16x button-combos at wall): b0 +6, b3 +3, b7 +138 (C003..FF04 pause/menu sweep; FF04 = padding junk but parity-safe; bytes verified real code except FF04).
- jumpup/jumpupsweep/eastjump/eastrun/westwalk/kneelsweep/repause/kneelstart/kneeltest/selectmenu/menuclose2-w leftovers: b0:9905, b3:88DC/88FB/8900/8504/8A06/8306/8405/8722, b1:8106 (npcwatch $7C-watch run), menuclose2/pausesb/upsweep +0.
- cv2-disasm 4f43a96. 9/9 + ROM-PARITY-OK.

## Mining round 11 (2026-12-03, password confirm+decode, 7 valid passwords, area-04 spawn)
- Confirm FOUND (pass11): A on row-3 cell 38 ($04F4=$26) -> $04EF 2->3 (AB5A) -> AE01 word[3] -> Start-wait ($ADB6) -> word[4] ($ADC5, $04F5 $C0-countdown ~128f) -> AE5E validate -> accept $04EF=5 (AED6) or reject back to 2 (AD35). Editor cells 38/39 (row3 col8/9) ARE reachable: Down + 8x Right from (0,0) (each press = 1 step; 25f hold = 3 steps at +3f/+11f/+19f, 10f hold = 1 step).
- Decode chain fully RE'd (bank4): AD16 (letter-1: $0540-1 -> $0530, zero-letter -> AD35 reject) -> AFA6 (F6=$053F&$0F key-idx, F7=($053F&$10)>>4|($053E&7)<<1) -> AF94 (s[0..13]-=F7) -> B205 (XOR 14B key[F6] from $B248+F6*14) -> B0DA (pack 16x5b -> $0520..29) -> AE3E (sum $0520-26 -> $0527/28) -> AE5E (sum==($0527,$0528) + bounds $0520<07, $0521 nibbles<$0A, $0522 nibbles<$09, $0523<$80, $0524<$10, $0525<$80, $0526<05; checksum is REAL, not vacuous). Forward model in work/pw_model.py validated vs pass11 live (16x $01 -> pack 7055023f1bb1fd28f400, sum 02CF != 28F4 -> reject, matches).
- Inversion via AFC7 unpack: pick d0..6 in-bounds, checksum -> d7/d8, brute-force F6/F7/d9 (65k) for s14/s15 key-consistency, cells=((s^key)+F7)&1F. Zero-state pw (F6=0/F7=0/d9=0): cells [14,1,10,16,4,15,24,27,22,7,30,18,17,29,0,0] (= key0 + [0,0]). d0=1..6 warps: same + s14 = 8,16,24,0,8,16 and s12 tweak (cells listed in work/pw_tapegen.py). Tape gen work/pw_tapegen.py (BFS nav avoiding row3-horizontal quirks, 10f D-presses, 25f A-presses).
- ALL 7 ACCEPTED (pw_d0_0..6 traces: $04EF 03 -> 05 via AED6 -> 00 game start). Spawn: area $300=04 (vs title-new-game 03/Jova), roomX 0000, sX $80, hp $10, lives 00, $8B=d0 (0..6 as crafted, all else 0). So $8B is NOT area; password path starts area 04. $8B effect unknown (identical spawn snapshot otherwise).
- Mining: b4 AD47/ADB6 (AD35-ADC5 now code) + b7 C6C3; baseline title path +0. cv2-disasm da14eed. 9/9 + ROM-PARITY-OK. Tapes kept (pw_d0_*.tape, nav_*.tape); 3.4GB of committed .edge bulk deleted (storage 95%->92%, 8.9G free); pw/baseline/nav edges kept until next round.
- NEXT: explore area-04 (walk east/west from pw spawn, transitions/NPCs/enemies); sweep other bytes ($83/$4C/$4D/$91/$92/$4A/$0434) for warp/item/level effects; Jova talk stays OPEN.

## Mining round 12 (2026-12-03, pw-town explore: same cage, new NPC set, $0300 corrected)
- pw_explore (d0_0 entry + Right 6000f + 6x Up + Left 6000f, $0458 watch): NO transitions (only boot+game-start $0458=00 writes). East walk parks roomX 0->0x0300 (sX 80->d8); west walk parks roomX 0, sX 0x27. Same 0300/0000 clamps as Jova.
- CORRECTION: $0300 is NOT area (earlier notes). It cycles 01-04 while walking (title path too: 02,03,04,01..; pw path identical while moving, constant 04 only when standing at spawn). Slot-0 object/anim state. Real area var still unknown ($030 stuck 00, $2C=03 both paths).
- New town, not Jova: password spawn roomX 0 (west end; title spawns 0x0300 east end). NPC set differs: pw day slots 6,7 = $35/$35 (two villagers, Jova has $35 + wall $2E); mid-town none; east end daytime none (no $2E wall NPC). Night falls ~fr14500 ($7B=05/$7C=27, same as talk13); night slots 6,7 = $17/$17 (night actors, replace villagers). hp $10 constant, no damage, no death.
- $91-menu analysis (bank7 Fxxx, pause status pages): $91 bits -> 5 item icons ($4E-52) + extra; $4A bits -> 7 icons; $92&04/08 -> $4C/$4D counts; $79 selects page ($02: $83/$86/$85; $04: $47/$46/$8B; $06: $49/$48; $08: $0434 text + $92 bits). So $91/$4A = inventory-bit flags (bounds: <$80 = 7 bits each), $92 = 4-bit flags, $83/$4C/$4D = counts. $8B = displayed stat.
- Mining: b7 E05B/E06B (night/$17 or clamp paths); cv2-disasm a3cfe2f, 9/9 + ROM-PARITY-OK.
- NEXT: items-all password ($91=$7F,$4A=$7F,$92=$0F + counts) -> talk/mansion test at east end; $0434 (d6) 1..4 sweep; real area var hunt ($0434? $030?).

## Mining round 13 (2026-12-03, TALK SOLVED: B-tap in proximity window)
- Talk trigger decoded (bank1 865D loop over NPC slots 6-7 + bank7 LCE1A/CE12/EBF0): proximity (|dx|<$0A+6, dy window) + NPC $03D8 bit6 SET + ($43==0 or $41==0) -> $86C7: $3F=$80, text $7F (ai=$2E: L8871[subid], else $04D4) and $40 (ai=$2E: subid|$20; $2F/$1E: $40; $2D: $A0; else ai). Per frame CDD5: $3F!=0 -> LCE1A: if $40&$E0==$60/$80 or B-tapped -> LCE36 ($3F=$FF) -> CE12 -> EBF0 dialog driver -> EF7A/EF80 text render ($7F slot, $7C cursor); B advances ($7A++ via $7A-dispatch); close -> $3F=0 (EF2D). Else countdown $3F-=$40.
- So: B-tap (whip button doubles as talk) while $3F!=0 (~64-frame window after proximity). Auto-dialog only for ai=$2D ($40=$A0&$E0=$80). Up/Down/Select/A all confirmed dead for talk (input dispatch 8723 handles only A/B-taps + held dirs).
- Proven live (pw_talkb: walk east + B every 30f): $86C7 fires fr1703-1719 (mid-town $35 pass), B-tap fr1720 -> LCE36 $3F=$FF fr1721 -> text $7F=$38 renders ($7A 01->04->08, $7C cursor 00->03...), B fr1750 advances/closes; second dialog fr1850. $2E wall NPC is 152px away at clamp (dx=$98) -> never in range; talkdense/contact failures explained (no B in window / out of range). Items NOT needed ($40=0 villager still dialogs via B).
- Mining: b3 892E (B-whip path) + b7 CE17 DB6C DC80 DC83 EB99 EBF5 EC28 EC37 EE51 EE54 EE59 EF22 EF25 EF7D (dialog driver/text engine); cv2-disasm 5e24d68, 9/9 + ROM-PARITY-OK. Tentries 906F/8F7D/DED8 manually seeded (direct-JMP tails the miner can't see).
- NEXT: full talk session (every villager, all pages via B-advance, both towns) for max dialog coverage; east exit (ferryman? $2C vertical?); death path (night $17 actors harmless so far - need overworld enemies); mansions.

## Mining round 14 (2026-12-03, talkpure kneel paths; items/contact +0; spawn correction)
- talkpure (pw entry + Up-taps + Down-kneels + dwells): b3 8787/8795 (Down-kneel: $0324+=4/LD3C0 then $03D8=03 kneel-state set, beside 87A2 stair check). items0-4 (full-item passwords $91=$7F/$4A=$7F/$92=$0F), talkitems (Up sweeps), contact (button matrix at wall) all +0. cv2-disasm 3965b67, 9/9 + ROM-PARITY-OK.
- CORRECTION: title path ALSO spawns west X=0000 (talkdense fr1325 X=0000 walking east; baseline parks at 0300 by fr2650). Round 11 and 12 notes saying title spawns at 0x0300 east end were wrong (that is where the walk tape ENDS). Both towns: west spawn, east clamp, same cage.
- items0-4 spawn identical except $434 = 00..04: $434 does NOT warp area (it is the text-id shown on pause page $08). NPC at spawn is slot7=$35 only (slot6 villager arrives later).
- NEXT: jovatalk (title path + B/30f east walk + west return + slow-B tail, 9800f, runs into nightfall ~7500) for Jova dialog + night-actor talk coverage; then east-exit hunt.

## Mining round 15 (2026-12-03, Jova talk session + nightfall transition)
- jovatalk (title path + B/30f east walk 1300-4300 + west return 4400-7400 + slow-B x10, 9800f, into night): 51 dialogs ($86C7 proximity x793, $3F=$FF via $CE3E; Jova day text slots $7F=$38/$4C, $7A max 8). Miner +0 everywhere (dialog driver fully covered by round 13). Tape committed as tapes/jovatalk.tape.
- Nightfall caught live at fr~8946: single $3F=$FF from $D7D7 (STA $3F at D7D5, watcher reports next-PC) with $2C=03->04, $7A=0, $7F=0; then $2C=04 (transition) -> 05 (fade) -> 06 -> 07 -> 03 gameplay, $82 0->1 (night), $3F held $FF to fr9256 (EF2D close), $7A auto-climbed to 8 with NO B presses. Jova night NPC slots all empty (no $17s here, unlike pw town).
- Bytes at D7C0-D7DF decode as a day/night clock + transition: D767 ticks $84->$85 (JSR D7CA 16-bit helper, JMP DEDE), D7A7 counts $86 minutes with rollover to $83 hours; $86==$06 (dawn) or $86==$18 (dusk) -> D7D3: $3F=$FF/$7A=0/$2C=04/$AA=1 + PLA PLA unwind + JMP CE11 (dialog). D7C0 handles the $83==$99 hour case. Single-fire JMP-ind tail (count 1 < miner threshold) so seeded manually: b7 +D7C0/D7CA/D7D3. cv2-disasm c8fa797, 9/9 + ROM-PARITY-OK.
- NEXT: east-exit hunt (wall tile render + collision probe at jump heights; door/ferryman hypotheses; pause-menu item-equip mapping for item-gated exits); death path needs overworld enemies (blocked on exit); then lift port + A/B parity.

## Mining round 16 (2026-12-03, pause-menu input paths; $90/$33 equip model decoded)
- pw_equip (items entry + Start + 21 probes + walk): b7 +7 (F008/F010 $91-icon loop, F056/F05E $4A-icon loop, F270 $4F-cursor loop, F2E4 close, F329). cv2-disasm 83d7949, 9/9 + ROM-PARITY-OK.
- Pause model decoded (bank7 F2xx/F237/F2A9/F2BD/F262/F275/LF28C/LF245 + gameplay D32E/D349/D34C + B-use 892B/D82F): pause opens on Start-tap ($26 0->1 via D32E, needs $27==0 and $21==0); D349->EF53 ($7A dispatch) maintains; Start toggles A/B pages ($79); Down on page B exits ($26->0). $4F = owned-item cursor (Left/Right move it 6<->1 in screen A). $90 = ACTIVE sub-item for B-use (D82F: free slot 3-5 + C5BB dispatch on $90 + consume + $90=0 reset).
- $90 is cycled ONLY with $33!=0: A->F2A9->LF28C ($90++ 1-9, ownership-validated vs $91/$4A), B->F237->LF245 ($90-- 9-wrap, unvalidated). $33 toggles on every D-pad/Select press (LF2D9) and is 0 in pause, 8 during entry, cleared at game start (AD4D). So $33==shop mode, set by merchant $FC dialog. Pause A/B with $33==0 only move $4F cursor (F262/F2BD) and never touch $90 (pw_equip $90 stayed 0: toggle parity canceled out - 10 D-pad/Select presses before B/A).
- $2E wall NPC confirmed white-crystal merchant (slot 50) but screen-dx ~83px (Simon 147 vs NPC 64) and dy ~99px vs 16px/($09+10) windows: unreachable from clamp. Exit needs holy water ($90 set via shop?) or wall-destroy via owned items (B-use with $90!=0 untested).
- NEXT: pw_menu3 (Up once for $33=1, then A x5 / B x2 with no toggles between, Start page B, Down exit, walk + gameplay B x3): expect $90!=0 then D82F throw (hearts drop?). Then wall test.

## Mining round 17 (2026-12-03, pause tails + use-dispatch vectors seeded)
- pw_menu4 (+2: F2A6 bcc-LF28C tail, F2BA jmp-F2DF) and pw_useall (+4: F2CD, F37E jsr-E394, F381 lda-53-jmp-EB9C, F3FB menu-close helper clearing 03C6 + $26=0). pw_equip/pw_use/pw_menu3 +0. LF28C (Right: Y=$90+1, wrap 9->1, auto-skip unowned) and LF245 (Left: 1->9 wrap, 0->FF danger) fully decoded. cv2-disasm 059eb0e, 9/9 + ROM-PARITY-OK (bank7 71.8 pct code).
- Seeded 8 C5BB use-dispatch vectors (da65 byte-exact table at D842, return-addr+1 compensation confirmed): CORRECT MAP 0->D83B(fail) 1->D8CF 2->D8D6 3->D8D6 4->D8A3 5->D80D 6->D89B 7->D892 8->D81A 9->D92E. (An earlier 1->D8CF..8->D92E reading was off by one: mispaired hex.)
- Gameplay B = bank3 892E: Up-HELD ($F7&$08) -> JSR D82F, CLC=fail->whip LDB55, SEC=success->throw anim LDD87. PLAIN B ALWAYS WHIPS - explains all null use results. Sub-item use = Up+B (controller byte $12). D82F scans ai slots 3-5 ($3B4+X), first free -> C5BB dispatch.
- NEXT: per-$90 Up+B wall tests (pw_usegap1-9).

## Mining round 18 (2026-12-03, usegap Up+B wall tests, vector map corrected)
- pw_usegap<T> (T=1..9, one $90 each: pw base + walk to wall x=768 + menu Up($33=1)+TxRight + close + Up+B): all rc=0. T=8/9 spent a heart ($4C 8->7 via hidden leaf D91A: LDA $4C/BNE/DEC $4C/sound-$20/STA $0197 ruling: WRITER PC=D923 logged). T=1..7 no spend. No transitions ($0458=0), wall holds.
- Miner +11 (all ai-projectile behavior): T=4 ($90=4->D8A3): D97D/D9A1/D9A4/D9A7/DA90/DA93/DA99; T=1 ($90=1->D8CF): DA62 (lifetime countdown -> ai=$80 despawn); T=9 ($90=9->D92E): D9B5/D9BF/D9C6. T=2,3,5,6,7,8 +0. cv2-disasm 8f634cc, 9/9 + ROM-PARITY-OK (bank7 72.2 pct).
- Snps (slots corrected to $3B4+i, earlier reads used slots 7-9 by off-by-4): T=4 ai=4 in slot3 for exactly 1 snp (spawned in wall, died <25f). T=8 fine trace (2f cadence): Up+B reached game ($F1=$F7=$48), slot1=$FF 20f (attack flash), slots 3-5 always 0. So $90=8->D81A (mid-JSR-$E04F $4F byte) executes garbage reaching D91A leaf: spends heart, NO throw. Item 8 is a DUD (dev table bug or dead slot); its garbage path is now partially mined via T=8 edge (+0, all reached code already known/seeded).
- WORKING MODEL: D8D6($90=2,3)/D80D(5)/D89B(6) start with LD856 spawn-collision check -> fail at wall face -> whip. D892(7) gated on $30==1 -> fail. D8CF(1, needs X==3)/D8A3(4, needs X==3)/D92E(9, costs $4D? observed $4C... open) throw unconditionally -> projectile spawns INSIDE wall -> dies. LD862 (PLA PLA -> LD83B) unwinds failures past D82F.
- NEXT: pw_gapdist9 (same as usegap9 but walk ends x~700, ~68px off the wall) to give holy water flight room; then 1/4 if needed. If flame touches wall with no transition, reconsider: kneel/height variants, other facings, or Mesen teleport past wall.

## Mining round 19 (2026-12-03, east-wall exit hunt -> CHURCH DOOR FOUND)
- East clamp = movement code (bank1 83F9 twin of bank3 838A): roomX locked at LD418 maxroom + LD3AC tile collision + scrX pinned E8<$F0 so no scroll-exit. $458 never written by any probe (Up/Down/Left/Up+B/Down+B/jump sweep). Holy water flame spawns at feet (zero-vel, immortal) 96px+ short of wall in password geometry; daggers die in wall; $90=2/3/5/6 never throw (unowned, no spend).
- Up-door decoded (bank3 879D: $8F>=0 + day $86 in [6,24) + up-probe==3 -> $50=L881F[Y] table, $2C=$09; $8F<0 -> $50+=6/$2C=$0B). Scroll-exit (8449: scrX>=F0 + $8F in {81,01} + $51=FF) unreachable from clamp.
- doorstop.tape (pw base + walk with 5 stopped Up presses): door at roomX~0x1F4 (x~500) -> fr10816 $50=$07/$2C=$09 via L8814/L881C. doorstop2: room-7 interior (columns/cross/stairs), NPC slot6 ai=$2D, auto-dialog slot $38 = FIRST THING TO DO IN THIS TOWN IS BUY A WHITE CRYSTAL. Both tapes committed.
- Miner: 15 edges (gapdist1-6/710/745/9, eastprobe, freshholy, arcfar2, doorsweep, doorstop, doorstop2): prg1 +7, prg3 +3. cv2-disasm 20fdf2e, 9/9 + ROM-PARITY-OK.
- NEXT: merchant ($2E white crystal) talk/buy flow (btalk sweep running); crystal effect; night coverage; death path once out.
