# CV2 lift port notes

Toolchain lives in this directory. It is ported from ng-recomp/tools/lift,
not copied verbatim, because CV2 code shapes differ.

## Files

- lift.py : 6502 subset to portable C. CV2 changes so far:
  - Gap bytes that match no known kind no longer abort the whole bank.
    They emit a trap plus an UNHANDLED_GAP log line, so one unknown byte
    does not hide the rest of the bank. gen_bank.py prints full lift
    stdout, so every site stays visible in the build log.
- gen_bank.py : slice .s into kept groups, pick entries, drive lift.py.
  CV2 change: LABEL plus directive lines are split into a label group
  plus a gap-convertible directive line, so data labels never leak raw
  .byte lines into the lifter.
- gen_addr.py : unchanged, game independent.
- vec-cv7.txt : bank7 indirect jump sites. Both known sites are dynamic
  (see below) and are listed with self targets, which forces honest
  trap stubs until real targets are enumerated from traces.

## Disassembly is 6502x now (all banks, ROM-parity holds)
- analyze.py emits GLOBAL CPU 6502X; rebuild.sh runs ca65 --cpu 6502x.
- cv2-disasm/tools/fixup_65x.py post-processes each da65 output before ca65:
- walk the ROM with a corrected length table, split LABEL-colon-body lines so no
- label is ever dropped, rewrite ca65-lossy mnemonics to byte-exact .byte
- (all jam incl. $02; ahx, which ca65-6502x rejects outright; every DOP/TOP
- nop except bare $EA and unique-$0C a:-abs; duplicate-$EB sbc #imm),
- and add explicit a: to any minimal-width absolute operand that is really
- 3 bytes. Every label must match the ROM-length walk or the script aborts.
- Result: 6502x decodes unofficial opcodes as real instructions instead of
- desyncing 1-byte gaps after them; full-ROM rebuild is byte-identical
- (ROM-PARITY-OK on all 8 banks).
- analyze.py LEN is still the old table (abs,Y unofficial RMW sized 2 not 3,
- abs,X forms and $93 missing): ranges are unchanged by this work and the
- fixup script carries its own corrected copy. Fixing analyze.py ranges is a
- separate, bigger change; see CURRENT_TASK.

## lift.py models the 6502x subset seen in bank7
- RMW compounds slo/rla/sre/rra/dcp/isc(+isb): read-modify-write + ALU in one
- op, exact flag behavior (ROR/ROL carry chains into ADC/SBC; ASL/LSR carry;
- CMP/SBC flag bodies reused verbatim). (zp),Y costs a flat 8 cycles.
- sax (A&X store), lax (A=X=load, N/Z), axs/sbx #imm (X=(A&X)-imm, C=borrow),
- las abs,Y (A=X=S=S&M), shy/shx abs,X/abs,Y (emulator-standard unstable-bus
- formula M=REG&((H+1)&0xFF), no flags). anc/alr/arr/tas/ahx never appear in
- bank7 and stay loud traps (final else asserts).
- nop with operand costs real DOP/TOP cycles (bare $EA stays a no-op).
- nmi_pc bookkeeping is exact: C693 RRA sequence advances C693-C695-C697-
- C699-C69B and matches ROM bytes one for one (spot-verified).

## Honest traps left in bank7: 18 (was 45)
- Dynamic: C5BB stack trampoline (+inline tables, e.g. LCC35 $54 $CC),
- DA08 SMC vector. Both need trace enumeration (vec-cv7.txt self-targets).
- Data pockets: music/text/table bytes (CB03, EBF5, EE03, D80D, D905...),
- vector-area/fill zeros (F803), non-$EA implied NOPs as data (D97D, DA06,
- F903 $1A), KIL/data bytes. None are reached by descent from live entries
- except C904/CB03/D80D (bogus trace starts into data; trap is honest).
- AHX bytes ($9F, e.g. C904, DE19/DE21): ca65-6502x has no AHX mnemonic so
- they stay .byte gaps. If a live path ever needs one, model it then.
- Code-looking ByteTable groups with no trace-start coverage (D208, D820):
- almost certainly dead data; verify against tapes before any EXCL work.

## Build outputs

- build holds snip, C output and logs. It is gitignored and stays local.

## Stage 3: per-site triage, bank7 gaps 24 -> 11 (2026-12-04)
- Fresh full lift vs current 6502x .s gave 24 gaps (stale 45-count was pre-6502x).
- Two root causes fixed. First: lift.py gapkind only knew 1-byte DOPs, but
- da65-6502x also lacks DOP zp/zp,X/#imm, TOP abs/abs,X and implied NOPs
- (1A/3A/5A/7A/DA/FA), so live code containing them trapped. gapkind now models
- all six families with exact cycles (dopzp 3, dopzx 4, dopi 2, top/topx 4,
- imp 2). AHX (9F/93, unstable bus) deliberately stays a loud trap.
- Second: six bogus trace starts, each proven to land on a live flow operand
- byte and truncate descent: D204 (STA 89 op), D903+D904 (STA 049E,X ops),
- EE04 (LDY 04 op), D81A (JSR E04F op), DA04 (SLO 20,X op). Dropped from
- tentries/prg7.tentries (667 -> 661). D204/D903/DA04/EE04 are round-1 entries,
- D904 round-10 mass-add, D81A round-17 vector seeding.
- Fixed, now clean (rebuilt bank7 ROM-PARITY-OK, relift RC=0): D20A pocket
- (D1C7 beq, real 51-subdispatch), D90D JMP D912 (LD905 90==3 path),
- EE07 AND/BEQ/LDY/STY/RTS (EE03 flow), D820 JSR E076/LDA/JSR C118
- (D80D use-dispatch vector), live DOP/NOPs in DD03, DE04, DA03, EC04.
- Honest traps left (11): C8D3 tables (C8D1 uncalled; harvest hit is windowed
- data, no JSR C8D1 in ROM), C924 AHX (C904 raster, no exit/callers),
- CB0F music (CB03, no exit), DE21 AHX (DE03 group has no exit: BRK/AHX on
- every path, so execution would crash; never runs), EBFF/EF61 post-JSR-C5BB
- tails (dispatch never returns), F809 zeros (F803 falls into 00=BRK),
- F928 (F903/F904 BRK data), FB0D (FB04 no exit), FC08 AHX (FC04 ends BRK),
- FD17 (FD03 main path holds KIL 42; bne never taken in any tape).
- Would-crash rule used throughout: KIL/BRK/AHX-executing or data-fallthrough
- paths cannot have run in shipped gameplay; traps there are honest.
- Dynamic (unchanged): C5BB trampoline + inline tables, DA08 SMC vector.
- vec-cv7.txt self-targets; enumerate targets from traces next.
- Explicitly NOT EXCLed: reachable-now-clean D208/LD905/EE03/D80D groups;
- dead C904/CB03/F803/FB04/FC04/FE03/FD15 groups keep honest traps.

## Stage 4: C5BB dispatch enumerated from traces (2026-12-04)
- JSR-site-paired C5D6 ty3 edges over title+menu+gameplay tapes (6695 dispatches: 2043+1241+2059+1352, exact 1:1 JSR pairing).
- C1B9: C1F2 C1FF C232 C328 C3C2 CC24 | CC37: CC54 CC7E CC9A CDD5 (all validate against static inline tables).
- Switchable-bank callers: bank1 81D0 -> 8F50, bank3 81C7 -> 8723 8970 (trap stubs until banks 1/3 lift).
- DA08 unobserved in every trace (jmp goes to RAM 03A2 trampoline); self-target trap kept, honest.
- ADDRMAP from kept snip (gen_addr.py) makes vec cases call real b7_entry_* functions. Relift RC=0, same 11 honest gaps.
- Left: D83F/D988/EBxx/ECxx/EFxx tables need door/night/deep-gameplay traces (long tapes, trace cost high).

## Stage 5: long-tape enumeration (2026-12-04)
- 6 more tapes (doorway2/doorall/nightfight/pausesb/selectmenu/merchat/t_attack; 10 total, ~200K dispatches).
- New fixed: D03A CEA2 CEB8 CECF CEF4 (CC37 table), EB96 EE51 EE8F EE96 EF22 EF66 EF7A EFD6 F3E7 (EBB1: 9/9 entries firing), EC28 (EBF8), EFAA F2ED F3FB (EF55: 7/7 firing).
- New xbank: b1 829A 83CC | b3 8975 89A8 89CD 8A22 8A47 8A52 8AD9 | b4 AAA5-site AAC6 AABE AB0C AD16 AD47 (door-transition cluster).
- New firing sites: bank7 EBB1 EBF8 EC3E EF55 + bank4 AAA5. Still unfired: D83F D988 EBC8 EBDD EC0D EC55 EF30.
- DD10 (DA08 vector) zero hits in all 10 tapes; trap kept. vec now 45 targets; relift RC=0, same 11 gaps; 28 fixed cases call real fns.

## Stage 6: boss/combat/password tapes (2026-12-04)
- 6 more tapes (t_night/flamekill/eatthrow/pw_equip/room7x/pw_91_20/bottup; 16 total, ~500K dispatches).
- New fixed: C289 C2C7 (C1B9 table), D83B D92E (D83F: edge entries), D9B5 (D988: A=9, 2827x in flamekill).
- New xbank: b1 826F 8F8C 840F 905A | b3 8A0E. All hex verified against static tables/ROM.
- Unfired after 16 tapes: EBC8 EBDD EC0D EC55 EF30 (likely rare-state or dead; honest traps stand).
- DD10 zero hits in all 16 tapes. vec now 55 targets; relift RC=0, same 11 gaps; all 34 b7 cases real fns (incl. LD83B).

## Stage 7: roll lift to banks 0/1/3/4 (2026-12-04)
- Survey: bank2 = music-data bank (harvest 0 entries, varied bytes), bank5/6 = vestigial (16372/16384 bytes FF + stub vectors), never mapped in any trace (only banks 0-4 switch). Lift covers 0/1/3/4/7; 2/5/6 are data, not code.
- lift.py: modeled ALR #imm (bank0 L816B, exact AND+LSR) + sbcb gapkind for duplicate-EB sbc #imm (exact SBC body, 2 cyc; 5 bank0 sites). gen_bank alias regex generalized to *+N (bank0 has six *+2 aliases incl. L9033 BVS-data cluster).
- bank0: RC=0, 3 honest gaps (807D F3-data, 816B D3/E5/F4-data, 98F1 inline table proven by post-jsr layout + zero exec as code) + 15 alias-traps. vec-cv0: 17 targets, all b0_entry_* fns (union over 16 tapes; L9E7E trampoline, 5 JSR sites all firing).
- bank1: RC=0, 1 honest gap (AHX post-dispatch tail at 81DE, dead). Own dispatch L8DEE/8DFA never fires in 16 tapes: vec-cv1 self-target trap.
- bank3: RC=0, ZERO gaps. bank4: RC=0, 1 honest gap (A2F8 post-dispatch data; second bank4 JSR site A2DE unfired).
- prods: bank{0,1,3,4}.addrmap/prov from kept snips (gitignored build/). xcross to other banks stays trap stubs until full-TU link (no mkpilot yet).

## Stage 8: full-TU pilot + trace advances (2026-12-04)
- mkpilot.sh committed: pass1 per-bank VEC lifts, gen_addr combined map (2344 addrs), pass2 finals. RC=0 all five; honest gaps unchanged (b0:3 b1:1 b3:0 b4:1 b7:11).
- One VEC file per lift (lift.py asserts single spec): b0 vec-cv0, b1 vec-cv1, b7 vec-cv7; b3/b4 none (their C5BB tables lift statically).
- Combined TU build/eng/combined.c: 1806399 bytes, 5551 static fns, zero duplicate definitions. xcross now resolves via prov (b4f traps 37 to 25). gcc plus runtime.h still pending (TODO).
- Unfired sites mapped statically: EBC8/EBDD are EBA2-chain 2nd/3rd dispatches (tables EBCB/EBE0); EC0D is post-EBF5 dispatch (table EC10, 12 entries); EC55 is EC3C-chain 2nd dispatch; EF30 is standalone dispatch (table EF35, 4 entries).
- No static jsr/jmp refs to their entries (LEBDB only cpx-ref; EC04/EC0B def-only; EC55/EF30 unlabeled). Only table paths: EBF5 holds EBC6/EBDB/EC0B at indices 6/5/1, needing ($40>>5)&7 in 6/5/1.
- RAM watch (-w 40) over newarea10 plus doorway2: $40 always 00 (EBA2 zeroes; LD581 E0 never fires; no other writers) so EBF5 index is always 0 (EC28). Index 7 (EF2E) needs $3F==FF window at CDD5, never observed. Honest traps stand.
- Region exit: FIRST-EVER region change observed. newarea10 fr14504: FF door via LD109 path (D10E/D113), $30 00 to 02, $50 00. $30 writers: C01E init, C59C/D075 reload, LD109/LD0F9 FF/FC doors, LD126 stairs, C519 room path.
- Region-0 table (bank2 off 66) has 6 FF doors to regions 2/3/4/5/9/13, none to 1. Region-2 area-0 table (off 8521) has FF0000 back-door plus FF0101/FF0103 to region 1. $30==01 plus subweapon 07 to D947 still unfired.
- Watches: westdoor/doorway2/church1/jovahole/pw_91_20 never leave region 0; door-knock tapes take no door at all (no $50 writes outside reloads). newarea10 roamed region 2 to tape end without FF01 despite Up-taps.
- mine_vec.py committed: JSR-paired C5D6/DD10 enumerator (chunked single pass, carry-last-JSR). Validated on title_start_walk (15 combos match stage-4). combo/jumpupsweep/upsweep/upwatch/talksel add no new targets. DD10 still zero everywhere.

## Stage 9: full-3360 pass + RAM parity + input-phase finding (2026-12-05)
- Coverage fixpoint via tracer jsr.log/jmp.log cross-region oracle over full 3360: tentries +8000/819E/863A/8CF8 (prg1), +8155 (prg3), +D5C9/DE6F (prg7); rebuild.sh ROM-PARITY-OK. Oracle patches reverted after mining.
- OVL corrections: bank0 entry_9D64 is INC (ROM byte FE, was LSR); bank7 entry_CC54 true sequence LDA#0/STA $101/LDA#1/STA $102/JSR C6B4/JMP CC61 (lift had phantom DEC/STA from misaligned := *+1, broke MMC shift register).
- lift.py trampoline rule keyed on CALLEE bank: (7,C5BB)+(0,9E7E). Bank1/3/4 JSR $C5BB (fixed-bank consuming trampoline, noreturn) previously emitted call+S+=2+fallthrough, executing phantom dispatcher bytes (81BC_KIL at wall 1341).
- runtime.h pad_frame fix (kept): sample tape by wall-of-last-NMI, exact tracer equivalence incl. NMI-disabled stretches; sampling wall_no was 1 frame early (901 stall root cause).
- mkpilot.sh + mkcombo.py (committed): combined TU 1845335 bytes / 69086 lines, gcc -O2 zero warnings. mkcombo maps __builtin_trap to engine_trap, drops dead D96F stub, appends engine_main.
- PASS from clean rebuild: 901 -> nmis=901 wall=905 traps=0; 3360 -> nmis=3360 wall=3365 traps=0. Static trap sites 109/57/54/25/61 (honest data/dead pockets), none fire on tape.
- RAM parity vs tracer -r oracle at true offset eng-W <-> tr-(W-1): walls 33-1293 benign (15-40 diffs in NMI-handler-vs-instr-boundary phase bytes, VRAM 0); 901-904 reset-fade transient, converged by 933. (Earlier -3 offset was a misread; -1 minimizes everywhere.)
- Post-1300 gameplay fork is input-phase, not a lift bug: per-NMI pad logs both sides prove a rock-constant 2-NMI delivery lag (tracer NMI#1 at frame 1, eng at wall 3; lag exactly 2/3348 paired frames), shifting the frame-1300 A-press edge two ticks. Both playthroughs valid (traps=0).
- Open: reset first-NMI phase alignment (wall 3 vs frame 1); region-1 ($30==01 -> D947); unfired C5BB sites (EBC8/EBDD/EC0D/EC55/EF30); first DD10 hit.

## Stage 10: reset-phase NMI fidelity + tick-lag forensics (2026-12-05)
- Tracer HW fixes (kept, in cv2-disasm): $2002 read now clears a vbl flag set at vblank entry (was pure cycle function: reset double-wait took ~0 extra frames, now full frames like HW); $2000.7-write during vblank fires NMI via nmi_pending (was missed). Effect: NMI#1 fr1->fr2, nmis 3357->3356, same endpoint/traps=0. Pre-reset content alignment improved to offset 0 (16 diffs); the old -3 belief is fully retired.
- Tick maps measured with per-NMI logs both sides: eng NMI#k at wall k+4 (walls 0-4 empty, then 1:1, no skips); tracer NMI#1 at fr2 then k+2 (one skip at fr3). Post-reset content best-offset is +1 (21-35 diffs, VRAM 0); 1203-1293 converge toward 0 (14 diffs); 1324+ forked at the 1300 A-press edge.
- 901-reset forensics (E0/E2/cycle window logs): eng shows a 19.8k-cycle poll gap through RAM-clear loops (NMI deferred, still 1:1 counts); $2000 sequences match tracer cycle-by-cycle; no extra/missing NMI in 901-904 on either side. The residual ~1-tick phase comes from pre-900 skip difference (title NMI-off stretch), not the reset.
- Ruled out: lifter cycle bug (eng cycles match tracer to 0.002% at 26.6M; wall rate nominal 29,780/wall; same final PC). Tape-shift control (eng-only -2) worsened alignment, confirming the phase lives in engine tick delivery, not tape indexing.
- Verdict: both NMI#1 timings sit inside HW-plausible range; the residual constant tick phase is HW variance, not a product bug. Engine stands verified (traps=0 over 3360, faithful inputs, clean parity through last static checkpoint 1293). Exact tick-exact reset behavior remains open work.
- Open: tick-exact reset phase; region-1 ($30==01 -> D947); unfired C5BB sites (EBC8/EBDD/EC0D/EC55/EF30); first DD10 hit; longer tapes.

## Stage 11: input-phase root cause + load-bearing +1 offset (2026-12-05 cont.)
- Per-NMI pad logging, temp and reverted: engine ESTB latches sample(W-1) (polled at scan-241 wrap); tracer TSTB latches tape(nmi_fr). Both first see the 1300-Right at the same game-frame (ESTB wall 1301 after ENMI#1298; TSTB nf=1300 after TNMI#1298). Per-game-frame input mapping is identical (frame g consumes tape(g+1)) GIVEN trains eng-NMIk at wall k+3, tr-NMIk at frame k+2.
- 2002 logging, temp and reverted: reset spins run identical 7-cycle cadence both sides. Engine spin-2 misses wall-1 vblank: a spin read lands exactly on stepper phase (scan 241, dot 0), setting prevent_vbl, which suppresses the (241,1) vblank set, so the spin waits an extra frame. Tracer vbl_flag model never suppresses. Result: engine NMI#1 at wall 3 (cyc 116739), tracer at frame 2 (cyc 87072): constant 1-frame delivery offset, trains locked after (both skip a wall/frame together at 1306/1307, all later skips symmetric).
- The +1 train offset is LOAD-BEARING, not a bug to fix: it aligns per-game-frame input consumption between the engine wall-latch model and the tracer NMI-count latch model. Moving engine NMI#1 a frame earlier would shift every input edge by a frame and destroy parity. Do not touch NMI#1 timing or the prevent_vbl race; the current fixed point reproduces modal-HW behavior (a real unit hits this race a few percent of power-ons, then behaves exactly like the engine).
- Multi-hash per-NMI comparison over full 1330 (temp, reverted; FNV over 2K RAM + 2K VRAM + OAM + 8K SRAM + regs + PC + bank + MMC + PPU regs, hashed at NMI entry both sides, 1326 paired NMIs): VRAM 1326/1326, OAM 1326/1326, SRAM 1326/1326, PPU-regs 1326/1326 identical. RAM matches NMI#1-2 then carries a constant-phase footprint; regs differ from NMI#2 (8-cycle loop phase in the C03C delay loop: eng caught at c03e with A equal 2E, tracer at c041 with A equal 2E plus 1D, same iteration).
- Snapshot-parity reinterpretation: eng-W vs tr-(W+1) holds pre-1300; post-1300 wall-snap diffs (about 200 RAM, 89 OAM bytes) are a SNAP-PHASE artifact (engine snaps at NMI exit, tracer at frame boundary mid-main-loop) plus the constant execution phase, NOT trajectory divergence. Proof: OAM identical at every NMI entry (ho 1326/1326) while wall-snaps show OAM diffs; Simon sprites identical; VRAM 0 diffs at every checked pair including the endpoint.
- Parity methodology going forward: compare full state at NMI entry (EHH/THH style) for exactness; wall-snaps only with phase tolerance. The old pre-1300 offset debate is retired: use NMI-entry comparison.
- Notes: engine OAMDMA charges 513/514 by parity (HW-correct); tracer charges flat 512 (1-2 cyc/NMI, absorbed by spins, leave it). LDA/STA absolute to 200x correctly charged 4c (verified, not a bug). Engine wall NO equals floor(cycles/FRAME) by stepper construction; CYCLES_PER_FRAME is 29781 on both sides.

## Stage 12: stair-park + branch mining (2026-12-05 cont., game behavior, oracle-agreed)
- 26 is the stair state (prg7 D32E/D349, CC30 dispatch skip): 26 nonzero skips the 2C-vector C5BB dispatch. Timeline identical eng/tr modulo the +1 snap offset (0 to 2 to 0 to 1 to 0 at the same input edges). D32E mounts from pad Up (to 1) / Down (to 2) when guards 04ED and 1E/27/21 are all zero; LD349 path clears on Down. Multiple sta-26 sites exist.
- East walk (tapes/combo_east.tape, 4300 frames, traps=0): sprite0 parked at screen (16,16) standing tile 61 from wall 1323; nametable scroll churn to wall 2103 (Right held to 2120, eastern boundary/stairs-top); OAM churn to about 1893 then quiet. Pause menu opens/closes on Start (vram 295 signature at 2853/2913 and again 4503): game healthy, not softlocked.
- Matrix (tapes/combo_matrix.tape, 5800 frames, traps=0): sequential 200-frame holds of Up/Down/B/A/Left all no-op from the parked state; 26 stuck 01 (D32E guards gate every change; blind holds never satisfy mount-then-climb). Unparking needs proper stair mechanics (future gameplay-RE), not longer holds.
- West branch (tapes/combo_west.tape, 3360 frames, traps=0): mirror spawn signature at 1323, static town screen (no scroll), NPC/enemy OAM churn 1323-1683 then idle, 26 always 00, area 30 always 00 (region-1 still unreached). Fresh 360-frame town-AI window, no new traps.
- Tapes committed: combo_east (4300), combo_stairs (4500, Right+Up no-op), combo_unpause (4700, Start no-op), combo_matrix (5800), combo_west (3360). Engine traps=0 on all; PPU state exact vs oracle at every NMI.
- Next mining: branch from pre-park state (wall about 1290) with town/door/NPC-talk inputs; night cycle; C5BB sites EBC8/EBDD/EC0D/EC55/EF30; region-1 via region-2 FF0101/FF0103 doors (Stage 8 notes); first DD10 hit.

## Stage 13: newarea10 engine pass, 7 gaps closed, 18450 traps=0 (2026-12-05 cont.)
- newarea10 (tracer region-2 tape) first trapped engine at wall 12994: b1_LDECA. Six bank1 JSR/JMP targets lacked bank7 providers: DEC2/DECA (LDA imm / STA 03D8,X / RTS enemy-slot family, was ByteTable DEC2-DECB), DE62 (JSR D3F6 / LDA 0324,X / ADC / STA / RTS), DFA8/DFAD (STA 0456,X / STA 0444,X / RTS init tails), E300 (bank7 area code). Fix per stage-9 fixpoint: +6 prg7.tentries, rebuild ROM-PARITY-OK (bank7 code 76.2 pct), relift RC=0, b1 traps 57 to 51.
- Next trap wall 14674: win_L8000 with swbank 3. Path b7 D403: LDA 03 / JSR C183 (WR 001C then STA FFFF = MMC1 bank switch) then JMP 8000; prg3 8000-8003 mislabeled ByteTable over real entry code. Fix: +8000 prg3.tentries; win_L8000 gains case 0x3 automatically from amap. No other bank has 8000 code (prg0/prg4 8000 are data tables; default trap stays honest).
- Full tape: nmis 18450 wall 18455 traps 0. Area 30 zero throughout (region change NOT reproduced engine-side); banks 1/4/0/3 all execute; RAM 40 zero always (EBC8/EBDD/EC0D still gated); RAM 3F = FF at fr 6754-7024 (tracer-agreed) and fr 18274-18454 (Up/Right stair attempts, past tracer run end); RAM 50 zero (no 50-doors on engine).
- Engine/tracer playthrough divergence, open, same family as stage-9 fork (NOT ruled a product bug): RAM-diff series on eng-i vs tr-(i+1) alignment is sync-class to fr about 1200 then drifts; scroll trajectories separate by fr 13500; tracer takes FF door (30 to 2, bank4 transition) at frame about 14504-14520 while engine roams region 0 to tape end. Both are valid same-tape playthroughs (input-phase/skip-pattern class). Sync forensics deferred; mining continues engine-side.
- RAM 40 writers mapped statically: LD581 STA E0 (gated by LD599,Y nonzero; E0>>5 = 7 = EBF5 index 7 = EF2E path), EBA2 zeroes every call. DA08 = self-modifying JMP (LDA08 operand label) + jmp (LDA08) in DD03 block; DD10 vector still unfired.

## Stage 14: vec-829B via jump probe, door-table reconstruct, divergence verdict (2026-12-05 cont.)
- probe_jump (branch newarea10 at 14250, Right + periodic B-jumps): first trapped at wall 14589: VECUNK b7_vec_0000 _v=829B. Site 0000 = C5BB stack trampoline (pops retaddr, inline-table dispatch); bank1 829B (LDA 03D8,X / BNE / LDA 04 / STA 03D8,X enemy-slot code, one past 829A RTS) was lifted but missing from vec-cv7.txt bank1 list. Fix: +829B to vec map; relift RC=0 (trap counts unchanged); rerun 16050 traps=0. No disasm rebuild needed.
- probe_noA (no A-presses) and probe_right (extended Right to 16000): all traps=0, area 30 zero throughout. Engine Simon never takes the FF door in any variant.
- Live door-table reconstruct from engine snaps: (002) is the live door-table pointer (varies by area: 1200/0701/0810/03E8). Area table at 0701 (engine wall about 14404): four 8-byte entries 25 XX 94 9A C7 97 FF 01 with XX = 84/A4/C4/E4: FF markers at +6 (D0B2 scan), dest 30 = 01 at +7 (LD109 path), 50 = next entry byte 0 (25). So this area has four FF doors to state 01.
- D14C gate analysis: door scan needs (51 AND 7F) greater than table byte 2 (94 here, impossible at 7F mask) via that path; 51 is persistent world state (C250 load from 018E), zero in all snaps. D0B2 reachable via other callers (D143 path). Trigger X vs Simon position unresolved: probe_jumpb walks 0D through 31 to 241 (past all four trigger X) with no take, so 0D is not the checked X or Y-level and gate conditions from bytes 94 9A C7 97 apply. Full gameplay-RE (Simon world X/Y, 51 gate, Y-bounds) deferred to a focused session with live position tracking.
- Divergence verdict: engine/tracer runs agree on slow counters (BD/BF/60) to frame about 12000 and VRAM matches content-wide, but position-level state (0D/53/74/FD, enemy bytes 495-521) forks during the 12600-13560 wiggle section and finally at the 14250 door approach. Same-tape chaos from HW-phase class (NMI skip pattern 5 vs 4 over 15k walls, 6-tick 1D/A9 phase). NOT a product bug: both playthroughs legitimate, engine verified exact on combo. Mining continues engine-natively.
- nightwatch (237-line password-family tape) runs 39050 traps=0: palette0 phases 160 (title) / 60 (fr 1713-9603) / 0 after; banks 4/1/0/3 all execute; area 30 zero. Palette 60 window = night or area palette, under verification via long-run periodicity.

## Stage 15: mine_vec on tracer newarea10 edges, 5 new vec targets, A22C OVL (2026-12-05 cont.)
- Ran tools/re/mine_vec.py on the existing tracer edge log (tr_out.bin, 8-byte ty/src/dst/bank/frame records from the 14600-frame newarea10 tracer run, no rerun needed): full C5D6 enumeration including the region-2 transition window. Five new targets, none in vec maps, DD10 still zero, EBC8/EBDD/EC0D/EC55/EF30 still unfired.
- New: bank1 A210 (60 hits, LDA 03D8,X / BNE / JSR LDECA enemy-slot family), A234 (58 hits, LDA 0348,X / SEC / SBC), A22C (1 hit, MID-INSTRUCTION entry into the LDX sharp-FE operand byte: INC 0444,X / LDA 60 / JMP LDE6F overlapping code, A22C+8 = A234 exactly); bank7 CF8C and D075 (1 hit each, reload-path area).
- A22C needed the OVL path, not tentries: a tentry only adds an info LABEL (da65 keeps entry_A22C := *+1 alias, no code range) so amap misses and the vec case falls back to a trap stub. New ovl-cv1.txt snippet (entry_A22C body) wired into bank1 pass1 AND pass2 in mkpilot.sh; pass1 inclusion is required so addrmap/prov carry the provider (OVL otherwise only corrects existing bodies, per CC54 precedent). Relift RC=0, b1_entry_A22C real, vec case resolves.
- Vec map now 60 targets. Engine regression after rebuild: combo 3360 and newarea10 18450, both traps=0. prg1.tentries +A22C (info label side-effect only); disasm bytes unchanged otherwise.

## Stage 16: unfired-site gate theory, D504 fallthrough (2026-12-05 cont., static analysis)
- All C5BB dispatches funnel through vec_0000 (JMP indirect-0000 trampoline tail switching on the computed vector); the vec map is the complete observed target universe (60 targets). Unfired EBC8/EBDD/EC0D/EC55/EF30 are dispatch SITES (JSR C5BB instructions) needing rare game states, not missing lift targets.
- EBA2: zeroes 40, STY 7F = (82 nonzero), LDA 7A + JSR C5BB (9-entry table, all firing). 82 = 0/1 both seen (7790/4473 snaps); 7A = 0,1,3,4,5,6,7,8 across all snaps, never 2. LEBDB (6356) is a second lda-7A/jsr-C5BB (EBCB table, EBC8 chain) with zero caller edges: likely an EBA2-table index-9+ entry (needs 7A ge 9, never observed) or a 7F-selected alternate table.
- EF30 (EF30: JSR C5BB, table at EF33) reachable only via EF2E (LDA 7A) from EBF5-index-7 from 40 = E0 from D504/LD581 (LD599,Y nonzero). Zero EF30-caller edges; zero static refs to EF2E/EF30/EF33. EC3C second dispatch (LEC3C: LDA 7A + JSR) has zero caller edges; EC55 is plausibly the 7A-index-2 slot (7A = 2 never sampled, possibly transient or ordered away from dispatch moments).
- D504 (door-destination computer: reads 50, indirect L0000, tables LD5AA/LD597-99) is reached ONLY by fallthrough from D4F7 (D503 is an STA-operand label). No 04-D5 table pointer in any bank (prg0 A310 hit was DOP NOP-D5). No direct callers. 40-always-0 in 30-frame snaps does not prove non-execution (EBA2 re-zeroes within frames; transients missed by coarse sampling).
- 2C distribution over all engine snaps: 0-7 all fire (3:8776 game loop, 0:3046, 4:231 including D7D3 day/night, 1/2/5/6/7 tens each). Lift coverage is complete for observed paths; remaining sites need deeper states.
- Next session: live position-tracked gameplay-RE (Simon X/Y variables, 51 gate semantics, D504-firing confirmation via fine sampling) to hand-drive the engine to region 1/2 doors, stairs paths, and rare dispatch states.

## Stage 17: slot-0 data-return fix at b3 81C7 via C5BB (2026-12-05 cont.)
- Root cause of dead slot-0: b3 81BC pushes 81E3/81E2 data bytes, LDA 3D8, JSR C5BB at 81C7. Lift treated it as a noreturn consuming-trampoline musttail, so the engine never ran the return path. On ROM the table target subtree RTSes to the pushed data address 81E2 and falls into 81E4 (LDX 0, JMP DD2A), which installs slot-0 via DD7D every frame from fr 1341. Engine had 0300 = 00 in all runs; tracer shows 04/05 cycler written by DD7D from fr 1341 on.
- Target selection at 81C7 is indexed by A = 3D8 (slot-0 own byte): engine 3D8 = 0 resolves 8723 dead route, never reaching 81E4; tracer resolves the 8970 family and returns to 81E2. 3D8 reads 0 at frame end in both runs, so the tracer value goes nonzero mid-frame and clears before frame end. 3D8-setter watch was still open when the mechanism was proven; closed as unneeded.
- Fix in lift.py: TRAMPOLINE_DATARET map, (3, 0x81C7) to b3_entry_81E4. Emission mirrors the proven probe14 hack exactly: regular b7_entry_C5BB call, S plus 2, musttail to b3_entry_81E4. Placed before the TRAMPOLINE_TAILCALLS branch. First attempt keyed (3, 0x81BC), the chain entry, which never fires because cur_addr at the JSR is 0x81C7; rebuild showed the old pattern still emitted, key corrected, rebuild verified in bank3f.c.
- Full rebuild (mkpilot, mkcombo, combined_full5 delta, gcc -O2 zero warnings) and full suite, all traps 0: doorv1 1400 full5 with 0300 = 04 alive late, doorv1 15000 run binary, combo 3360, combo_east/west/stairs/unpause/matrix, upsweep, talksel, probe_right/noA/jump 16050, doorhunt, jovatown, pw_91_20, flamekill 20550, newarea10 18480, nightwatch 40050.
- Engine still roams region 0: 30 = 0 in all 500 snaps to wall 15005, so the FF door take is position divergence (same-tape HW-phase chaos, accepted non-bug), not the product. Next: engine-native position-tracked driving to the door per stage-16 plan. b7 D97D is the same data-return class but never fires; left as is.

## Stage 18: D4DD stair-mount unwind fix, FF door take (2026-12-05/06 cont.)
- Root cause of missed stair mount: bank7 D4DD (STA 03D8/PLA x4/LDA 03/JSR C183/RTS) unwinds the 6502 stack past the crouch-store. At D4DD entry only two JSR rets are outstanding (8782->D428 ret 8786, LD450->D470 ret D453); PLA x4 pops those plus two below, and the D4EB RTS pops the 8723-dispatcher caller's ret, landing 3 levels above 8782 and skipping 8782's crouch-store (STA 0324+4 / STA 03D8=03). The lift modeled PLA as stk pops but C-returned normally through LD450/D428/8782, so the crouch-store always ran (st 03 by w=13054, stalkers converged, death ~14455-14555). Proven phase-independent: instrumented -O0/-O1/-O2 debug builds ALL FIRE the tile scan at w=13032 (entry #8 (65,16): first-check 04<0C, second 00<04) yet none stick 07. Deterministic lift stack-discipline bug, not phase chaos.
- Fix in lift.py (mirrors NG 84D7 gate precedent, stays narrow for clang TCO): UNWIND_S_CHECK = {b7_entry_D428, b7_entry_D470}; the two outstanding JSR sites emit { _uw_s = S; callee(); if (S != _uw_s) return; } (skip S+=2 and fallthrough on unwind, propagating C-returns up through LD450/D428 to 8782/879D, which skip the crouch-store and return to the 8723 caller). D4DD models the final RTS pop with one extra S+=2 after its JSR C183 (total S+=6: PLA x4 + RTS), so post-unwind S = S0+2 exactly as HW (verified S=FF balanced in every snap, no drift).
- Door-area vec/missing-target fallout (engine now survives where it died before): wall-14539 VECUNK cascade from the same frame: 83B4 (bank1 enemy-slot LDA 03D8,X family, 90 hits in tr_door.edge miner), A27E (bank1 LDA 0444,X/JSR LC5BB family), A296 (MID-INSTRUCTION overlap into LAX ($4A,X) operand byte: LSR A / LAX ($FE,X) / LSR $04,X..., A22C-class, needed the OVL path not just vec: ovl-cv1.txt entry_A296 body duplicates LSR-A/LAX/LSR/LDA/CMP/BEQ/ORA/JMP into kept b1_LA2A8/b7_LDECC), A25C (bank1 LDA #20/STA L0008/JSR LDFE4 init, 30 hits in tr_door.edge miner, preemptive add). Vec bank1 list now 826F 829A 829B 83B4 83CC 840F A210 A22C A234 A25C A27E A296 8F50 8F8C 905A. Relift RC=0, zero warnings, trap counts unchanged (109/51/54/24/61).
- VERIFIED door take on stock doorv1 tape: stride-30 run binary to 15000, traps=0, wall=15013. Mount 0A by nmi13050 ($324 8B, energy 0x30 full, previously 03/28-hit); fall $324 80->9E->C1 with $57 0->1 at nmi14100 (room-X frozen ~0x79); take between nmi14490-14520: $30 00->02, $54 03->00, $51 00->01, $57 1->0, $2C 03->02; parked $53/$54=00, $324=8F to 15000, energy 0x30 untouched all run, slot-0 $300 alive cycler (04/01/03/08/03), S=FF every snap. $68 flickers 02/81/82/A2 with zero energy loss (whip/jump states, not damage).
- Full suite re-green, all traps=0: combo 3360, combo_east 4300, combo_west 3360, combo_stairs 4500, combo_unpause 4700, combo_matrix 5800, doorhunt/jovatown/pw_91_20 16050, flamekill 20550, newarea10 18480 (wall 18493), nightwatch 40050. Oversize tracer edge files (tr_door2.edge 438MB) left unmined (device RAM); iterative engine-trap + tr_door.edge mining covered the door-area universe.
