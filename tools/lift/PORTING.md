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
