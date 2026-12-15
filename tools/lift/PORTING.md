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
## Stage 19: position-tracked RE begins (2026-12-12, resumed session)
- Baseline: clean mkpilot.sh rebuild reproduces stage 18 exactly (trap counts 109/51/54/24/61, same 16 honest gaps, combined.c 1850678B); mkcombo 69258 lines, gcc -O2 clean; native suite ALL GREEN traps=0 (combo/door/night/doorv1/newarea10/flamekill set).
- Method: engine eng_snap.bin (every 30 NMIs: 2K RAM + 2K VRAM + 64B footer with nmi_pc/regs/swbank/fr) parsed by cv2pos.py (session scratch; watch addrs 53/54 roomX, 348 scrX, FC/FD scroll, 30 area, 2C mode/trans, 51 world-state, 57 roomY, 324 pose, 80 hp, 82 day/night, 46/47 exp, 48/49 hearts). Change-only rows; validated on flamekill + doorv1 trajectories.
- doorv1 FF-door take with position context (fr 14464-14592): approach room-X 00/03 with scrX 348 climbing to E7 at 57=01; take fr ~14494-14524: 30 00->02, 348 E7->10 (new-region west spawn), 51 00->01, 57 1->0, 2C 03->02->03; post-take pose 324 BD->AB->8F, scroll FC 04->21. Live door table at area 0701 (from stage 14): four 8-byte entries 25 XX 94 9A C7 97 FF 01, XX = 84/A4/C4/E4 (probable door X positions); Simon reached scrX E7 (past E4?) with no take until the FF frame, so X-match alone does not fire it; Y-level (57) + gate bytes 94 9A C7 97 + 51 semantics still open.
- NEXT: doorhunt2 branch tape (newarea10 full prefix + Up+Right/Up+Left/Up+Right/Right sweep to fr 26000) to probe region-1 back-doors FF0101/FF0103 from post-take region-2 state; then Y-level variants at door X candidates.
## Stage 20: post-take park is an engine/tracer divergence (2026-12-12, hypothesis + decisive test)
- doorhunt3 input matrix result: engine Simon animates (B-whip 3D8=04, A-jump 3D8=02/446=01 + scroll creep, Down-kneel, Start/Select move $26 00->01->00/02) so pad path is live (F1 tracks every tape mask in game bits), but position NEVER moves: room 00/00 + scrX 10 from fr 14592 to 30702 across Up+Right/Up+Left/Right/Left/Up holds of 1000-2000f each. Start/Select DO act ($26 pause/item states), so this is a movement lock, not input death.
- $51 red herring retired: $51=01 is staged take data, loaded from $018E by the C519 transition path (like $30/$50 from $018B/$018D); C258 zeroing is the other (reset) path. $51=01 is correct post-take state, not a stuck flag.
- Why it is a DIVERGENCE, not game design: the same tape drives the tracer roaming region 2 (stage-13/15 mining premise), while the engine parks. Take register values matched (stage 18) but post-take behavior does not; the take may deposit subtly different sub-state ($51/$57/pose/room-init) OR the movement code path diverges.
- Decisive test (running): tracer newarea10 to fr 15600 with -r snaps every 30 (trdoor2snap.bin) -> parse post-take $51/$57/324/position with cv2pos.py and diff against engine doorhunt2 trajectory. If tracer $51 clears to 00 and Simon walks -> find the clearer path the engine skips. If tracer also parks -> it is real game state (room-0 lock needing item/door), pivot to inventory/door-state RE.
## Stage 21: two doors, not one bug (2026-12-12, analysis)
- Take-window $02/$03 table pointers: ENGINE $83B7, TRACER $F807 (both 00/00 pre-take, $8F 00 vs 41). Same deposit (room 00/00 scrX 10, $30=02), different live door tables => engine and tracer took DIFFERENT doors of the four FF entries (area 0701: XX=84/A4/C4/E4).
- Lanes: FF-lane (D0B2 CMP #$FF BEQ LD109) takes DIRECT with no D21C clear; other opcode lanes (FC/FB/FA/rest) run sta $50 + JSR D21C (the $51 gate/clear) first. Engine 845A-entry STA $51=01 (Y=01, skips ORA) then FF-lane take, $51 stays 01. Tracer 845A STA 01 then non-FF lane D21C clear to 00, then take.
- Root cause of the door pick: 847A scan match depends on Y/$8F/position at scan time, all NMI-phase-shifted (documented +1 offset + skip-pattern chaos family, stages 9/13/14). Engine phase => door X; tracer phase => door Y. Same tape, legitimately different doors.
- Open: whether HW (Mesen, this tape) takes door X (park = real game quirk for that power-on phase; document + close) or door Y (walk = engine genuine path-selection bug; hunt scan-state drift). Mesen run decides. Note stage-11: real units hit engine-like phase a few percent of power-ons, so a park outcome would be HW-true, not an emulation artifact.
## Stage 22: Mesen tiebreak -- HW walks, engine has a genuine path-selection bug (2026-12-12, verdict)
- Mesen oracle (mesen-run.cjs, stock cv2-usa.nes, newarea10 tape to fr 14700, probes 51/53/54/348/30/2c/324/82/40/3f/57/50, watch 748/2c/3d8/53/348/82, snaps every 30): RESULT till 14700, 2392 track points, outputs in tools/mesen/tr-take.{log,json,hashes,ram*} (untracked).
- HW take window: 748/2c/3d8/53/348/82 watch rows show approach 348 climbing E4-by-10s (14490 E4) at 57=01/2c=03, take at fr 14503-14504 (348 F0->10, 2c 10->2), then WALK east: 348 16->17->18...->128 by fr 14700, framebuffer hash changing every frame (never frozen). Same walk the tracer showed, opposite of the engine park.
- HW post-take RAM (snaps): fr14520 02=07 03=F8 (ptr F807) 8F=41 51=00 30=02 53/54=00/00 348=10 57=00 324=BD 2c=02; fr14550+ 02/03=00/07 then 01/07 (table walk), 51=00 throughout, 348=1C/3A/58/76 climbing, 80 30->28 by fr14670, 324 BD->B8. HW took the F807 door (8F=41, the tracer door) with the D21C clear ($51=00).
- Engine on the same tape: ($02/$03)=$83B7, 8F=00, $51=01, parks at 348=10 forever. Per the stage-21 decision rule this is a GENUINE ENGINE PATH-SELECTION BUG, not a real game quirk: HW deterministically takes door Y and walks.
- Note the pre-take position delta: HW 348=E4 at fr14490 vs engine 348=E7 (doorv1-pos) -- engine ~3px ahead at the same wall clock. The 847A scan match (Y/$8F/position at scan time) is NMI-phase-shifted (+1 offset + skip-pattern chaos family, stages 9/13/14); 3px is enough to select a different door entry of the four FF doors (area 0701 XX=84/A4/C4/E4). Next: read the lifted 847A/D0B2/D136/D257/D109/D21C bodies to map exactly which state the scan consumes, then hunt where the engine position integration gains its lead (movement/phase, not the take code itself -- take code ran correctly for the door it matched).
## Stage 23: the take is identical -- divergence is post-take only (2026-12-12, proven)
- Mesen rerun (tr-take2, watch 00/01/02/03/50/8f/30/51/53/54/348/57/324/2c + 10-frame snaps) gives HW frame-by-frame: fr14502 348=F0 51=01 2c=08; fr14503 ($00)=$8042 ($30=00 -> [F7AB]=$8042) ($02)=$F9FF $30=02 $51=01 2c=0A; fr14504 $51=00 $8F=41 ($00)=$0700 ($02)=$022F 2c=02 348=10. HW takes the SAME door through the SAME pointer with the SAME FF lane, then clears $51 and sets $8F within ONE frame.
- Engine D2-instrumented run (engd2, -O2, same tape/ROM): wall 14505 D257 with $30=00 ($00)=$8042 $50=00 ($02)=$F9FF; D0BA opcode $FF at Y=06; LD109 take. Identical take. ROM confirms: bank2 [$8042]=FF F9; bank7 [$FA05]=$FF (opcode) [$FA06]=$02 (area) [$FA07]=$00 ($50).
- So the STAGE-21 two-doors theory is DEAD: both runs take via ($02)=$F9FF/FF-lane (the $83B7/$F807 in snaps are post-take scratch from the new-area scan, not the take pointer). The $51=01-vs-00 split happens AFTER identical takes.
- Engine take.log walls 14505-14580: post-take chain is D136->D257->D234->D143->D14C->D0B2->D0B8->LD109 (wall 14505), LCFF2/D000 STA $2C=2 (wall 14506), then NOTHING take-related until wall 14537: CD47 ($30=02) -> CD63 WR $8F=$41 + CCE6 INC $2C (2->3). NO D21C/D22B/C519/C258/D008 anywhere in 14505-14580: the $51 clearer NEVER runs in the engine.
- Engine $2C=$0A handler = LCFF2: WR $348/WR $420 + JSR C7FD + JSR C578 + STA $2C=2. No transition payload (no clear, no C519, no CD3D). The HW clearer (tracer: D22B at take+2, = take+1 Mesen frames with the +1 offset) runs inside HW's $0A-handler chain, which the engine either skips or exits early.
- $51 is therefore the park cause candidate (world-state busy flag: movement gated while $51!=0 -- HW clears it, engine doesn't), with $8F=$41 arriving ~32 walls late as a second symptom. NEXT: tracer -w 50/51 + -w 8F runs (this session) name the exact HW clearer PC and its call chain; diff against the engine's LCFF2 path to find the skipped branch.
## Stage 24: take-unwind fix -- D075 dispatched, Simon walks (2026-12-12)
- Root cause (proven by tracer edges + ROM bytes, not a phase/state issue): the door
  take ends in D11B PLA/PLA/RTS. On HW this pops the CFA7->D136 ret and RTS-lands
  in the NMI chain, SKIPPING the CFAA/E789/CFCE/LCFF2 tail (incl. STA $2C=2). The
  lift C-returned into CFA7, which double-popped (ate an NMI ret, masked by
  NMI-S-RESTORE) and ran the spurious tail, clobbering $2C $0A->02. Hence the
  take+1 NMI dispatched $02->CC9A instead of $0A->D075: D21C ($51 clear) and CD42
  ($8F=$41) never ran, $51 stuck at 01, Simon parked. Same unwind family as the
  stage-18 D4DD stair fix.
- Edge proof (23M-edge tracer run): JSR CFAA->E789, CFF8->C7FD, CFFB->C578 fire ONLY
  on the D075 frame (fr14505), never on take frames. ROM: CFA7 = JSR D136 / JSR
  E789; D11B = LDA 00/STA 8E/LDA 0A/STA 2C/PLA/PLA/RTS; D0B8 BEQ D109. HW stack at
  D11B: [NMI rets..., CFAA] -> PLA/PLA eats CFAA, RTS consumes one NMI ret and runs
  the NMI tail (C08A/C88A...), exactly what the fixed lift now does.
- Fix (lift.py, mirrors stage-18 pattern): UNWIND_S_CHECK += {b7_entry_D136,
  b7_entry_D15B} -> 8 guarded JSR sites (CFA7/D012/D022/D047 x136, CC86/CF45/
  D061/D0A7 x15B); transparent for balanced callees. Disasm: +84F5 tentry (bank3;
  D3F6 switches to bank3 before JSR $84F5) -> win_L84F5 case 0x3 auto, new-area
  code (bank3 $84F5: JSR $8879...) now runs. Rebuild RC=0 ROM-PARITY-OK, trap
  counts unchanged (109/51/54/24/61).
- Verified: newarea10 full 18550 traps=0. Take+1 snap fr14524: $30=02, 348=E7->10,
  $51=00, $8F=41, $57 1->0; then east walk 348 10->21->3F->5D->7B (fr14524-14644),
  live door tables 02/03=DA/A4->00/07->01/07, scroll FC E3. HW-identical per
  tr-take2 (Mesen: $51=00 $8F=41 walk 16->128). Old wall-14644 trap (b7_L84F5 stub)
  resolved by the 84F5 provider; no new traps on any suite tape.
- NMI-S-RESTORE FF->01@C03C (~58/full run) is PRE-EXISTING (present in pre-fix
  engd2/engd2b stderr at same signature 60x), not caused by this fix.
- Full battery post-fix ALL GREEN traps=0 (15 tapes, RC=0): combo 3360,
  combo_east 4300, combo_west 3360, combo_stairs 4500, combo_unpause 4700,
  combo_matrix 5800, doorhunt/jovatown/pw_91_20 16050, flamekill 20550,
  newarea10 18550, nightwatch 40050, doorv1 15000, doorhunt2 26000,
  doorhunt3 31000. det-x2 MATCH: newarea10, doorv1, combo (sha256 of
  eng_snap.bin identical across runs).
- doorhunt3 post-take sample (now walks/ranges/fights): east walk
  348 10->80 by fr14704, room-X 53 00->F8, transition $2C 03->01->02->03 +
  $80 refill 00->30 at fr15544 (death/respawn), room 38/01 roam to fr16924+,
  traps=0. Region-1/2 doors + stairs + rare dispatches (EBC8/EC0D/EC55/EF30,
  DD10, $30==01->D947) remain the open RE list.
## Stage 25: instrumented WR logging + entity-slot layout (2026-12-12)
- Method (scratch only, gitignored under tools/lift/build/engbin/hpw, never
  committed): runtime.h copy with WR hook logging (wall, addr, old, new) with
  site attribution via nmi_poll site arg; wall-gated window; stock eng for
  trajectories, lethal-8978 variant for kill bait. Log volume ~45KB/frame.
- Slots: 18 entities (X 0..17), SoA. Field bases $0300+$12k ($300 $312 $324
  $336 $348 $35A $36C $37E $390 $3A2 $3B4 $3C6 $3D8 $3EA $3FC) + $0400-$0520
  extension. DF4D clears 23 fields per slot (03B4 0420 03C6 03FC 0432 03D8
  0300 0312 0348 035A 0324 0336 04D4 0420 04C2 04F8 0390 03A2 036C 037E
  047A 048C 049E). 5 DF4D callers: D0A7 D9A4 DCBF DF42 x2 (deactivation,
  not death specifically: despawns + death cleanup share it).
- Field $324 is X-POSITION, not HP: b7 E0E0 triangle-waves it +-1-3/frame
  ($9D-$C0 patrol); spawn values $80/$A0/$C0 via b1 8168 (LDA $09 -> STA
  $0324+X, table-driven); knockback +-4 via b3 8978 (LDA $0324 SEC SBC #4
  STA $0324, gated by $F7.2) / 8787 (CLC ADC #4); writeback via 8506
  (STA $0324,X, A = ($94=[$00]&$F8) - [$00] - 1 jitter from 84F5 chain).
- Player: HP $80 (LD35F STA, 8/hit observed, also 16-hits elsewhere), hearts
  $48/$49 (875C/DEDE BCD add), pos $53/$54/$56/$57 (E72C/E75B/E789 split;
  E75B $58+X is position staging, NOT exp), day/night $82, exp $46/$47
  (LD518 16-bit add via D4F7->D504 chain, gated by A>$8B + E373 Z).
- CORRECTIONS to prior guesses: nightwatch $59 increments are Simon walking
  (position), not kills; flamekill has no kills (Simon 48->40->32 only);
  $46/$47 never written in ANY tape so far.
## Stage 26: kill hunt, negative result + confirmed hook sites (2026-12-12)
- 6 tapes (~150k frames: flamekill nightwatch doorv1 killfarm takefarm
  takefarm4): ZERO enemy kills, ZERO $46/$47 writes, ZERO D504/LD518 fires.
  Tapes committed: killfarm.tape (nightwatch + Right/B mash to 30000,
  trap-free; day/night $82 0->1->0 at ~15300/~27000; Simon parks X=0,
  never hit, exp 0) and takefarm4.tape (newarea10 verbatim to 15600 +
  Right/B mash to 26000, trap-free; take preserved $30=2 at 14520; Simon
  dies x3 at 15360/16200/17220 then game-over park; 8506-path 19x,
  8978 0x post-take).
- Lethal-8978 scratch patch (STA 0 when wall>14550) never triggered post-take:
  post-take whip never connects via the validated path (892E hit test +
  D82F collision + $F7 flags -> 8978). Pre-take area-1 connects (8978 2x,
  delta 4). 8506-path post-take events are position sync, not damage.
- Confirmed future hook sites (stock defaults, all observed live): 8978
  SBC #4 + 8787 ADC #4 (knockback pair); 8506 STA chain (84F5<-84F3<-D3F6
  post-take region code); 8168 spawn STAs (table-driven); LD35F player
  damage; DF42 $03B4 CMP #$3C state gate; E16B bit-clear AI ticks.
- OPEN (needs a real kill: Mesen hand-drive or whip-connectable post-take
  setup): enemy HP field identity (NOT $324), HP->0 death check, exp award
  observation, per-site spawn-HP values. No vendor changes shipped: no
  verified HP sites, no placeholders.
## Stage 27: EXP level-up + B>=6 clear live-pinned; vec_0000 completion (2026-12-13)
- Poke run (POKE 46=99) proved BCD add (0099+3=0102) and L0 threshold /data/data/com.termux/files/usr/bin/sh100:
  D518 tier=01>00 award, D53A no-clear (B=00), D581 B 0->1 -- then died
  wall+1 at C5BB ret=EBFA -> (/data/data/com.termux/files/usr/bin/sh000)= -> VECUNK trap (missing vec case).
- C5BB = JSR-to-table trampoline: pops retaddr as table base, Ath entry ->
  (/data/data/com.termux/files/usr/bin/sh000)->vec_0000. Site EBF8 (LDA 0;JSR E373;LSR;AND#7, 8 entries):
  EC28 EC0B EC53 EC28 EC28 EBDB EBC6 EF2E. A=7 -> EF2E (LDA A;JSR C5BB;
  JMP BEF trampoline-chain site, same family as EBC6/EBDB/EC0B/EC53).
  Post-JSR bytes never execute (C5BB pops retaddr; RTS returns to pre-JSR
  caller; lift models JSR-C5BB as musttail tail-call, tails dead) -- so the
  JMP BEF / table-garbage tails and their _KIL stubs are dead by
  construction (same family as pre-existing LEC3C_KIL/C1B7_KIL).
- Fix: tentries prg7 += EBDB EBC6 EC53 EF2E EF3B EF4C EC7C, -= EC03 EC04
  (table bytes bulk-mined as code: dead garbage-decode, no callers, never in
  probe logs; removal lets EC0B decode as real entry_EC0B); vec-cv7 0000-7
  += EBDB EBC6 EC0B EC53 EFD2 EF2E EF3B EF4C EC7C. EF2E nested table @EF33
  (idx A): EF4C EF3B EC7C EF22 -- all verified ROM code. EBC6/EBDB/EC53
  are backward trampoline-chain refs (LDA A;JSR C5BB).
- Trap census new-vs-old TU: +6 -1 = net +5 (61->66, all dead tails:
  EBC6/EC0B/EC53_KIL + EBC6/EBDB bodies + b7_L3BEF stub; EC04_KIL gone).
- Clear test needed area-4 tiers: tier=[P+(0>>1)] nibble (even 0 high
  nibble, odd low), P=word[D5A9+2*0]. Area 0 max tier 6 -> D53A-clear
  unreachable there (D518 strict >: Z or !C -> LD546 reject). 0=04 poke
  took genuine CE53 area branch (CMP#4 -> JMP , bank1) -> silent stub
  trap: bank1  valid code (LDA /data/data/com.termux/files/usr/bin/sh3D8...) in ByteTable A7CA-A9E5.
  Fix: prg1.tentries += A914 (win_LA914 auto-generated). Clear pinned:
  POKE 8B:06,30:04,50:04,46:34,47:12 -> tier=0A>06 award 1234+3=1237 ->
  D53A CLEAR e46=e47=00, traps=0 to wall 18055.
- Battery on new TU ALL GREEN traps=0 (15 tapes, rc=0): combo 3360,
  combo_east 4300, combo_west 3360, combo_stairs 4500, combo_unpause 4700,
  combo_matrix 5800, doorhunt/jovatown/pw_91_20 16050, flamekill 20550,
  newarea10 18550, nightwatch 40050, doorv1 15000, doorhunt2 26000,
  doorhunt3 31000. det-x2 MATCH combo/newarea10/doorv1 (snap sha256).
- ROM-PARITY-OK after each disasm regen. Residual honest traps: C1F1/C20F
  (C1B9 table, unbounded $18 index, unproven), other tables unobserved
  entries, $7A>=4 at EF2E nested table, win_ defaults on wrong swbank.
## Stage 28: doorw1 VECUNK C5FF closed, Y-wrap frankenword target (2026-12-13)
- doorw1 tape (per-type spawn-HP sweep) trapped at wall 14347: VECUNK b7_vec_0000 _v=C5FF, rc=42.
- Root cause PROVEN, not a divergence: the 81C6 dispatch (b3_entry_81BC) indexes its jump table with Ath=$3D8. At wall 14347 $3D8=FF (DECC store), so entry 255 wraps: Y1=FF reads mem[base+FF]=FF, Y2 wraps to 0 reading mem[base]=C5, giving frankenword target C5FF. Mesen HW oracle shows the SAME $3D8=FF at frame 14345 and sails on: on HW the jump lands mid-function at C5FF (inside the b7_entry_C5EF body: BNE $C605; with flags from the trampoline it falls into $C601+ memset code) and the game continues. The lift had no tentry/vec-case for C5FF, so the engine trapped.
- Fix: prg7.tentries += C5FF (regen adds info label entry_C5FF); vec-cv7 0000-7 += C5FF. Disasm rebuild ROM-PARITY-OK all banks + ROM-PARITY-OK. mkpilot rebuilt TU: new case C5FF to b7_entry_C5FF plus split-out C5FF body (BNE to $C605, fallthrough $C601 to $C603...).
- Trap census UNCHANGED at 304 (109/51/54/24/66): no new honest sites, so no frontend change needed (build_cv2.sh 304 / cv2_vendor.py 303 stand).
- Verify on new TU: doorw1 rc=0 traps=0 to wall 15082 (was VECUNK at 14347). Full 16-tape battery ALL GREEN rc=0 traps=0: combo 3360, combo_east 4300, combo_west 3360, combo_stairs 4500, combo_unpause 4700, combo_matrix 5800, doorhunt/jovatown/pw_91_20 16050, flamekill 20550, newarea10 18550, nightwatch 40050, doorv1 15000, doorhunt2 26000, doorhunt3 31000, doorw1 15000. det-x2 MATCH on combo, doorv1, newarea10 reruns.
## Stage 29: per-type spawn HP crawled (static table decode + live proof, 2026-12-13)
- Spawn records are [x,y,type,hp] quads, FF-terminated, staged by b1_entry_8000:
  Y=$30<<1; ($00)=word[@0x8192+Y]; Y=$50<<1; ($08)=word[($00)+Y]; Y=$51<<1;
  ($3D)=word[($08)+Y]. Area 0: ($3D)=0x90AC. Area 2: ($3D)=0x9FE4. Both match
  live PTR3D hooks exactly; 20/20 live spawns (doorw1 + newarea10) match ROM
  bytes at list+Y-1/Y (type/hp).
- Full enumeration (290 ROM-resident lists, areas 0-5; area 6 RAM-staged,
  area 7 no ROM data, both skipped with notes): 68 (area,type) combos.
  Table bounds are dense-pointer runs with break-on-first-invalid; the live
  lists anchor ($50,$51)=(0,0); same-type hp rises with room depth (e.g.
  area-2 type 03: hp 01 near start, 02 deeper, 0F in late rooms).
- Doubling rule CORRECTED to code-exact (b1_L810D CMP chain): single, no ASL,
  if $82==0, $30==1, or type in {21,22,25,26,27,2D,2E,2F,34}; else doubled.
  (Old note said 28/30 single -- wrong: 0x28-0x2C double, 0x2D-0x2F single,
  0x30-0x33 double, 0x34 single. Live $82=01 always, so type rule applied.)
- Bit7-set types (A4-BC) are a variant set (hp up to 0x6A, doubled to D4);
  814D gates A4 + $82 in nonzero areas -- exact semantics OPEN. Types
  0x42/0x43/0x44 are transformer types (hit code), hp 00/special.
- Shipped to frontend: CV2SPAWN table in src/pack/cv2stats.js (per area:type
  -> record hp + final hp + screen count + live flags), fixed NODBL set,
  read-only spawn reference table in the CV2 editor, verifier pins incl.
  ROM cross-checks of both live lists (verify-pack-cv2stats.mjs).

## Stage 30: newarea26 VECUNK 8F0B closed (81D0-table A=$42) + preemptive neighbors (2026-12-13)
- Region sweep (60 tapes newarea*+door*) died on newarea26 at wall 11987 (nmis=11986): C5BB trampoline via CE0B->81AA->JSR 81D0, target 8F0B, no vec_0000 case -> VECUNK. Pinned with an instrumented native TU (fprintf at C5BB dispatch: tgt=8F0B, last of a CC24/CDD5/8970/8F0B cycle).
- 81D0-table layout confirmed empirically (base = retaddr = site+2, entry A = lo-hi word at base+2A+1): the single table yields all observed landings (A=41/43->8F50, A=42->8F0B, A=45/46/47->83CC). A is $03B4[X] (LDA $03B4,X immediately before JSR).
- Fix: vec-cv7 0000-1 += 838F 8EE2 8F0B 8F7D (8F0B observed; 8F7D A=44, 838F A=48/49/51, 8EE2 A=40 preemptive -- all have prg1 tentries, valid LDA-$03D8,X dispatch code, existing b1 entries). No disasm change (8F0B already a tentry). Regen: trap census UNCHANGED 109/51/54/24/66 (304).
- Note: tracer/engine shear at walls 9650-9670 (ndiff 35->280) is a SEPARATE pre-existing path split (tracer walks bank0 C5BB targets CC24/CC9A/CDD5, all in vec; engine path self-consistent to 11992). Mesen oracle agrees with tracer on position-independent state ($1E2 music/sfx pattern byte-exact); Simon-X phase differs (lag-frame counting). Not blocking: engine path traps only on the now-closed 8F0B.
- Battery on new TU ALL GREEN traps=0 (17 tapes): 16-tape standard set + newarea26 full 14800 (was VECUNK at 11987, now to wall 15144). det-x2 MATCH x3 (combo/doorv1/newarea10 snap sha256).

## Stage 31: D841/D98B C5BB-table cascade closed (D8A3/D91A observed + D9BB behind + verified neighbors) (2026-12-13)
- Full-corpus sweep on stage-30 TU (67 tapes: 46 newarea + 21 door/combo, each to last-frame+500) found 2 open C5BB (nmi_pc=C5D6) traps: newarea31 _v=D91A @23002, newarea36-42 _v=D8A3 @19952. Instrumented TU (base/index/target print at C5D6) pinned both to ONE table at D841 (JSR at D83F, base=retaddr=D841, entry A=word[D842+2A], A=$90 via LDA $90): A0=04->D8A3, A0=08->D91A.
- D841 table fully decoded (11 entries 00-0A): 00 D83B(v) 01 D8CF 02/03 D8D6 04 D8A3(obs) 05 D80D 06 D89B 07 D892 08 D91A(obs) 09 D92E(v) 0A 9686 (bank-unknown switchable target, skipped). All 00-09 are genuine code with tentries + lifted fns.
- D91A was ByteTable-misclassified genuine code (A5 4C D0 03 4C 3B D8 C6... = LDA $4C/BNE/JMP D83B/DEC, mirrors D92E family): disasm tentries += D91A, ByteTable D91A-D92D dissolved into Code D856-D967, regen ROM-PARITY-OK.
- Cascade: with D8A3 closed, newarea37/40 died LATER at wall 22649 on _v=D9BB (D98B table: JSR at D988, base=D98A, entry A=word[D98B+2A], A=$03B4[X]; A0=00/08->D9BB). D9BB is a lone RTS inside entry_D9B5 (unwind-skip, same family as stage-23 D109/CFAA): disasm tentries += D9BB, regen ROM-PARITY-OK.
- Fix (vec-cv7 0000-7 += 14): observed D8A3 D91A D9BB + D841 verified neighbors D80D D89B D892 D8CF D8D6 + D98B verified entries DA62 DA90 (existing tentries) and D968 (JMP D9CF) D9AF (leaf) D9D7 DA53 (JSR D9CF) carved from ByteTable (all bodies link to existing fns). Skipped: DAB3 (body JMPS to undiscovered DB0F), D9A0 (smc data word target), 9686 (bank unknown).
- Regen census UNCHANGED 109/51/54/24/66 (304). Battery 17/17 traps=0 + full 67-tape sweep ALL GREEN (incl. newarea40 full 36200, newarea39 34350) + det-x2 MATCH x3 (combo/doorv1/newarea10, hashes identical to stage-30).
- Open: 9650-9670 tracer/engine shear (unchanged, still unexplained); D841-0A/9686, DAB3/DB0F, D9A0 (all unobserved indices).
## Stage 32: C1BC/AAA8 C5BB-inline-table cascade closed (C3CB + AE24 observed, verified neighbors) (2026-12-13)
- DriveC (doorhunt3-derived east + Up-tap grid, area 2) died on stage-31 TU at wall 36867 (C5BB trampoline, target C3CB) and, with C3CB closed, one wall later at 36868 (target AE24). Instrumented TU pinned both: C3CB via the C5BB-inline table at C1BC (JSR C5BB at C1B9, LDA $18 index; Up-tap phase), AE24 via the bank4 C5BB-inline table at AAA8 (JSR C5BB at AAA5).
- C1BC table fully decoded (16 LE words from C1BC): C1F2 C1FF C1F1 C20F C232 CC24 C289 C2C7 C328 C409 C411 C3CB C436 C424 C43D C3C2. 8 were already vec'd in earlier stages; stage-32 carves the remaining genuine-code entries C1F1 (RTS tail, entry_C1F1) C20F C3CB (LDY $19 family) C424 C436 C43D. Skipped C409/C411: bodies are JSR C183 + JMP $A16A/$A1B4 (switchable-bank JMP targets, same family as stage-31 DAB3 skip).
- AAA8 table fully decoded (11 LE words from AAA8): AABE AAC6 AB0C AD16 ADB6 AD47 AE24 ADC6 ADD6 AE02 AEE1. Stage-32 carves observed AE24 (JSR AF21 family) + code-verified neighbors ADC6 ADD6 AE02 AEE1 + ADB6 (already tentried, vec-only add). Uncarved idx0-3,5 (AABE AAC6 AB0C AD16 AD47, all genuine code by first-bytes inspection) stay honest traps (same standing as DA08).
- Disasm (fb72c47 + 5f9a58f, pushed): prg7 tentries += C1F1 C20F C3CB C424 C436 C43D; prg4 tentries += AE24 ADC6 ADD6 AE02 AEE1; regens ROM-PARITY-OK.
- Fix (vec-cv7: 0000-7 += C1F1 C20F C3CB C424 C436 C43D; 0000-4 += ADB6 AE24 ADC6 ADD6 AE02 AEE1). Regen census 304 -> 309 (+5 honest bank4<->bank7 cross-bank win_L wrappers, same honesty class as existing win_ stubs).
- Battery on new TU ALL GREEN traps=0 (17 tapes) + driveC full 46500 (was VECUNK at 36867, now clean) + det-x2 MATCH x3.
- Open: 9650-9670 shear (unchanged); C1BC C409/C411, AAA8 idx0-3,5, D841-0A/9686, DAB3/DB0F, D9A0 (all unobserved indices).
## Stage 33: a02r07 re-entry cascade closed (A3E8 bank1 + 8E1C bank1 site-0008 + CD7C bank7) (2026-12-14)
- Round-trip a02r07<->town03 proven deathless (west take w17856 X=0F s51=FF -> town03 s30=00 s50=03 spawn E9; east take-back w17923 X=F0 s51=01 -> a02r07 s30=02 s50=07 spawn X=10; 67w). Holding take direction too long walks into town03 pit (death Y=FB hp00 exp wipe, area00 rule) -- autopilot releases promptly.
- 2nd entry to a02r07 trapped at +35w (w17958): VECUNK b7_vec_0000 _v=A3E8 nmi_pc=C5D6. A3E8 = bank1 LDA-$03D8,X dispatch family (bytes BD D8 03, same as 81C6/81D0). Fix: prg1.tentries += A3E8; vec-cv7 0000-1 += A3E8.
- Next trap at +99w (w18022): VECUNK b1_vec_0008 _v=8E1C. 8E1C = bank1 small routine (bytes 06 00 26 01 60...). Fix: prg1.tentries += 8E1C; vec-cv1 0008-1 += 8E1C (site 0008 previously only target 0008).
- Tier6 path trap (pocket02 room-load): TRAP-DURING-RUN w17632 ENDTRAP b7_LA767 nmi_pc=CD7C. CD7C = bank7 JMP $A767 (bytes 4C 67 A7). Fix: prg7.tentries += CD7C; vec-cv7 0000-7 += CD7C.
- Disasm regens ROM-PARITY-OK (both tentries). mkpilot census UNCHANGED 109/51/54/29/66 (309, matches stage-32). Note: lift emits duplicate b7_entry_D96F trap stub alongside the real used fn; removed the stub line in the committed combined.c snapshot (real fn kept) so the TU compiles.
- Battery on new TU: f207u round-trip (was VECUNK A3E8 at 17958) now clean to 19500 traps=0 (take-back + east walk; end-of-tape death hp00/lives00 is tape overrun holding Right into enemies, not a trap). f207t/f207e farm proof still green.
- Open: natural a02r07 re-entry spawns 5D/5E ground types (vs force-entry 66/0F aerials); flame-37 + whips both miss (Y-mismatch suspected, touch hits land) -- jump-attack or other tier5 rooms next; CD7C pocket02 path untested past lift; 9650-9670 shear unchanged.
## Stage 34: west-chain room-load cascade closed (836C observed + preemptive neighbors, pocket02/0203/0204 + take-table decode) (2026-12-14)
- Westward scout from town02 (00,02): west take ($51=FF zone, ($02)=FAC2 record 2) fires at X<10 into pocket02 (02,02, east spawn X=E9); pocket02 X=80 is a ONE-WAY wall (blocks westward from east) jumped over via platform climb (Up at X~E5 to Y=AD, west walk to X~84-85, full jump-west x6 lands X=67); west-edge take (X<10, 8449 eval runs every wall, fires ground or mid-air) into 0203 (02,03, spawn E9); 0203 west take into 0204 (02,04, spawn E9, ($02)=0231). 0204-west take SELF-LOOPS (X=0F->E9, same room, s51 81->80, enemy refresh, no SCOUT line); 0204-east (F0) take returns to 0203-west (X=10); 0203-east (F0) to pocket02-west (X=10); pocket02-east (F0) to town02-east (F0); town02-east-F0 is auto-teleport stairs (X=F0 + any horizontal movement -> X=10/11; idle at F0 is safe); town02 X=80 ladder (Y=AD top, shaft Y=C1, no exits); town02 X=66 pit -> 0000 death (area-00 rule: exp wipe); 0204 pit -> 0000 death; 0000 entry = hard freeze (X/Y/sub static, game code still runs, take-lock); a02r07-east F0 = auto-teleport stairs to X=10/11 (fires even during no-input idle); a02r07-west take -> town03 (00,03); town03-west take self-loops to E9; town03-east (F0) take-back to a02r07-F0. $8F==41 does NOT block takes (fires on all take walls; old ==81/01 decode corrected). Take zones X<0x10 / X>=F0. Full room graph in session probe logs (west11/east3/t3e).
- Lift cascade (all verified real ROM code): pocket02 load path CD7C (bank7 JMP $A767, stage-33) -> bank1 $A767 -> CE6F (JMP $A785) -> $A785 + JSR callee $A7B8 -> VECUNK 8425 (LDA-$03D8,X dispatch, C5BB table at $845D) -> table entries 8463, 846C, 847F, 84B9 -> JSR $DE7B (fixed-bank target, bank7 tentry, auto-resolved) -> VECUNK 84EA -> site-0008 VECUNK 8E0E (bank1 JSR-table at $8DFA). 0203/0204 load path: 8335 -> A7CA -> A7F2. 0204 load path: VECUNK b7_vec_0000 _v=836C at wall 42922 (bank1 file off 17276: BD D8 03 = LDA-$03D8,X dispatch family). 836C family decodes 4 entries (836C/838F/83B4/83CC); 838F/83B4/83CC already lifted (stage-30 preemptive) -- only 836C new. 836C's taken path ($03D8==0) needs only JMP $DED0 (lifted); unreached callees DD2A/E010/8629 (+DD65/8C8A/8E26/C0A9) stay honest-trap stubs.
- Tier table (static re-decode, corrects even-only reading): D5B5($30=00) highs 1,2,3,5,6,2 / odd-$50 lows (00,01)=2 (00,03)=3 (00,05)=4 (00,07)=0 (00,09)=1; D5BF($30=02) (02,06)=3 (02,07)=5 (02,08)=5 (02,09)=0 (02,0A)=6; D5B9($30=01)->6; D5C4($30=03)->6; D5C7($30=04)->3. Reachable set {0002,0202,0203,0204,a02r07,town03,0000} holds no other tier-5/6 farm room ((02,08),(00,06),(02,0A),(03,00) statically unreachable). town03 recon (tier 3) unfarmable: entry enemies (slot6 0x13 X=4E, slot7 0x03 X=7D) despawn ~31 walls after the west self-loop landing with Simon idle (no throw, no kill, xp flat 0600, zero 0x8C orbs); entry X=0F sits inside the west-take zone so east-facing throw is infeasible (instant self-loop) -- transit corridor, not a farm.
- Fix: prg1.tentries += A767 A785 A7B8 8425 8463 846C 847F 84B9 84EA 8E0E 8335 A7CA A7F2 836C; prg7.tentries += DE7B; vec-cv7 0000-1 += 8425 8463 846C 847F 84B9 84EA 8335 A7CA A7F2 836C; vec-cv1 0008-1 += 8E0E; new vec-cv1 line `7F84 1 FFFF` (RAM-vector dispatch site; FFFF = observed uninitialized-RAM value, honest-trap in the stage-28 C5FF spirit). Disasm regens ROM-PARITY-OK both banks + full ROM. mkpilot census 309 -> 313 (+4 win_L cross-bank wrappers 8D12/A7B8/A767/A785, same accepted class as stage-32 +5; +1 LFFFF +1 vec-7F84 default; +1 dup D96F stub re-emitted, dropped by vendor/mkcombo; -2 LA767/LA785 stubs converted to real functions). Fresh lift file 313 traps = 312 after D96F drop: frontend gates (build_cv2.sh 309, cv2_vendor.py 308) move to 313/312 on next rebuild. Shipped wasm (stage-33 TU) unaffected for natural play (west chain blocked by town02 X=66 pit; force-entry only).
- Battery on new TU (mkcombo + gcc -O0, eng_batt34): 17/17 traps=0 rc=0 (16-tape standard set through doorw1 15082 + a02r07 round-trip tape 19500, committed name for uncommitted f207u; was VECUNK A3E8 at 17958 on stage-33 TU, now clean). det-x2 MATCH (combo byte-identical; doorv1 identical modulo wall-clock WATCH watchdog). AP probe_west11 48000 walls traps=0 (LIFT VERIFIED; run ends in 0000 limbo by design).
- Open: 9650-9670 tracer/engine shear (unchanged, still unexplained); C1BC C409/C411, AAA8 idx0-3,5, D841-0A/9686, DAB3/DB0F, D9A0, 836C-family callees DD2A/E010/8629 (+DD65/8C8A/8E26/C0A9) (all unobserved indices); town02 (03,00) tier-6 record exists but unreachable via east take ($8F gate never satisfied in practice).
## Stage 35: town02-east take forced to (03,00) tier-6 room + load cascade closed (2026-12-14)
- East recon from town02 (00,02): east take EXISTS (Y06 record FF->(03,00), ($02)=FAC2 shared base) but never fires naturally. $8F gate decoded: room-load LCD63 writes $8F=80/81 only for $30=02 rooms; town02 ($30=00) keeps $8F=41; stairs (D003/D03A EOR bit0) give 40; 81/01 never occurs in town02 in practice. Forced $8F=81 + jump-over the X=80 wall (stairs climb to Y~9E/AD, east jump-bursts, take zone X>=F0) fires the take -> (03,00) spawn X=F0 Y=9F s51=01. X=80 is a wall, not a take zone.
- Lift cascade (all verified real ROM code): CD83 (bank7 JMP $AD96, in already-lifted LCD7F CMP-#03 dispatch) -> bank1 AD96 (A0 00 A2 00 ... real) -> CE76 (bank7 JMP $ADB4, CMP-#03/BNE chain) -> bank1 ADB4 (JSR $ADE7 (lifted) + ...) -> VECUNK C5D6 site vectors B1BD then AE66 (both BD D8 03 LDA-$03D8,X dispatch family). Fix: prg1.tentries += AD96 ADB4 B1BD AE66; prg7.tentries += CD83 CE76; vec-cv7 0000-1 += B1BD AE66. Cross-bank auto-resolved via win_LAD96/win_LADB4 wrappers (same class as stage-32/34 win_L). Disasm regens ROM-PARITY-OK both banks + full ROM. mkpilot census 313 -> 314 (+1 net from ADB4 subtree; LAD96/LADB4 stubs converted to wrappers). D96F dup stub still re-emitted (drop it vendor/mkcombo-style). Probe-TU footgun documented: fresh mkpilot output uses raw __builtin_trap stubs -- post-pass REQUIRED (forward decl + rewrite to engine_trap(__func__) + D96F drop), else silent SIGTRAP death RC=133 with no TRAP line.
- (03,00) recon: orb AWARD proven live (forced natural-field 8C at Simon -> exp +9, hp untouched), consistent with static tier 6 (D5C4). Room: enemies slot6 type 0x1E X=40 + slot7 type 0x38 X=80; pit at X~80 east (fall Y=FB -> 0000 death room); spawn F0 lands safe at X=2C (west of pit) with zero input. West-side farm STERILE: flame thrown from X=2C kills nothing in 1500w (1E/38 hold at 40/80 and never approach; Simon takes 0 damage over the full 28k-wall stay, exp flat). East-side (pit crossing) untested. Natural entry stays blocked ($8F gate); force-entry only.
- Farm status: a02r07 PJ27 champion stands (settle50/WAIT135, 15c/13p; finer grid settle 30/40/45/48/52/55/60/90 + WAIT 95-275 ALL <= champion; lives-math cap ~0063 re-confirmed). 1B-hazard forensics closed: w3d8=06/f4f8=40 is VICTIM state (Simon hurt/knockback + 64-wall invuln countdown), not an attacker signature; platjump west flight is FIXED-ARC (jump-hold duration irrelevant, identical drops at identical walls); platform top is crossed by own flame (39,AF) so walk-off exits get hit there; landing +-1px around the platform west edge (0x39 ground-safe vs 0x3A platform-catch) decides the platform lottery. 8 dodge variants (PJ35-42: cut/brake/short-hop/walk-off/east-takeoff/land-brake/drift/period) all <= PJ27.
- Open: (03,00) east-side farm (pit jump + 1E/38 contact damage unknown); (02,08)/(00,06) still unreachable; heal/lives mechanics none found; 9650-9670 shear unchanged. Shipped wasm/vendor gates unchanged (313/312, pilot-only stage).
## Stage 36: shop-cascade ECC7/ED4A/EE2A/EF1E closed (vec-only), battery 18/18 (2026-12-15)
- Richbuy tape died on the shop route: VECUNK chain ECC7 -> ED4A -> EE2A -> EF1E (all bank7 genuine code; tentries preexisted from earlier sweeps, vec-only fix). ECC7 = shop menu/price display (bytes 20 80 EF = JSR $EF80 ...); EF1E = JMP EF7A tail (heal EBE0-table[5] route = SHOP -- heal-avenue context, no natural trigger outside shops).
- Fix: vec-cv7 0000-7 += ECC7 ED4A EE2A EF1E. No disasm change. mkpilot census UNCHANGED 314. Disasm regens ROM-PARITY-OK.
- Battery on new TU (mkcombo + gcc -O0, engVerifyECC7): 18/18 traps=0 (17-tape standard set + richbuy 16000, was VECUNK on old TU).
- Open: 9650-9670 shear unchanged; C1BC C409/C411, AAA8 idx0-3,5, D841-0A/9686, DAB3/DB0F, D9A0 (all unobserved indices).

## Stage 37: A185 VECUNK closed (take-tracer west-chain scout) (2026-12-15)
- Take-tracer (force area00 s30=00 s50=00 + west sweep -> NATURAL a02r07 entry proven: TAKE-FIRED r=0000 s51=FF base=F9FF Y=03 dest=0207 @17823, bank7 record FF 02 07; natural spawns = type 0x06 patrols) died at wall 19502: VECUNK b7_vec_0000 _v=A185 (bank1 LDA-$03D8,X dispatch family, bytes BD D8 03 ...).
- Fix: prg1.tentries += A185 (+prg1_auto.info Code range $A185-$A374); vec-cv7 0000-1 += A185. 125-fn subtree all verified real ROM code. Disasm regen ROM-PARITY-OK. mkpilot census 314 -> 311.
- Verification: tracer rerun past 19502 clean (next trap A367 @23255, take_trace5.log).
- Open: same as stage 36.

## Stage 38: A367 VECUNK closed (2026-12-15)
- Same tracer died at wall 23255: VECUNK b7_vec_0000 _v=A367 (bank1 genuine code, bytes 20 85 08 = JSR $0885 ...). 6-fn subtree all verified real.
- Fix: prg1.tentries += A367; vec-cv7 0000-1 += A367. Regen ROM-PARITY-OK. Census 311 unchanged (take_trace6.log next).
- Verification: rerun past 23255 clean (next trap A37B @23256).
- Open: same as stage 36.

## Stage 39: A37B VECUNK closed (2026-12-15)
- Same tracer died at wall 23256: VECUNK b7_vec_0000 _v=A37B (bank1 AI-reader family: LDA $1D / LDY $0456,X). 5-fn subtree all verified real.
- Fix: prg1.tentries += A37B; vec-cv7 0000-1 += A37B. Regen ROM-PARITY-OK. Census 311 -> 313.
- Verification: rerun past 23256 clean (next trap A3A0 @23282, take_trace7.log).
- Open: same as stage 36.

## Stage 40: A3A0 + A3BE cascade closed (2026-12-15)
- Same tracer died at wall 23282: VECUNK b7_vec_0000 _v=A3A0 (bank1 LDA-$03D8,X dispatch family: BD D8 03 ..., JSR E010 + LDA $03C6,X subtree); with A3A0 closed, died next wall 23283: VECUNK b7_vec_0000 _v=A3BE (bank1 AI-reader family: LDA $0468,X / LDA $1D). Both verified real ROM code.
- Fix: prg1.tentries += A3A0 A3BE (+prg1_auto.info); vec-cv7 0000-1 += A3A0 A3BE. Regen ROM-PARITY-OK (all banks). Census 313 final (109/55/54/29/66).
- Verification: tracer past 23283 clean; full 17-tape battery on final TU (mkcombo + gcc -O0, eng_batt_final: 16-tape standard set through doorw1 15082 + a02r07 round-trip f207u 19500) ALL GREEN traps=0 rc=0; farm probe series throw16-throw20 (~130k walls) traps=0 throughout.
- Farm verdict (a02r07 natural 06-patrol room, throw-gated $2C==03 + grounded-throw + flame-hug + sniper variants): exactly ONE productive phase (throw16 visit-1: flame 9F + hug [98,A8], 2 kills +6 exp same-wall collect, cost 1 death + 18hp). All other geometries 0 kills: walking patrols cross the flame between 32-wall hit-tests unharmed (E9-hold: patrols reach Simon at DC, 11px from flame, and never die -- SLOTDIED+$2E forensics over 26000w: 06-vacations on ODD $2E (0B/BD/13) with ZERO orb spawns = despawns, not fade-kills); only linger-to-attack overlap kills (~200-300w) while trading ~4 hits. Drops fade 50% ($2E EVEN). No-heal/no-lives-gain (proven) caps yield at ~4 orbs/run vs 31 needed for L2 (0600->0102). L2 via a02r07 farm: BLOCKED. Pocket PJ27 cap ~0063 stands. West chain closed (0204-west self-loops, no take out).
- Open: same unobserved-index list as stage 36.
