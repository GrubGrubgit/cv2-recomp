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

## Known CV2 shapes, from the bank7 pilot

- RRA unofficial opcode (63 hex, RRA zp,X) used in live code, for example
  the routine at C693. da65 emits these bytes as data, which desyncs the
  linear disassembly after them. lift.py does not model RRA yet.
  Status: diagnosed, fix pending.
- Stack trampoline at C5BB: pops return address, jumps through a table
  placed after the caller. Targets are per caller. Status: dynamic,
  pending trace enumeration.
- SMC vector at DA08 (LDA08 is runtime patched operand bytes).
  Status: dynamic, pending trace enumeration.
- Data pockets inside Code ranges: text, music, sprite and table data,
  for example C8xx tables, EBxx music data, Fxxx font and text. da65
  decodes some data bytes as code. Status: 45 unhandled gap sites are
  logged, with ROM context kept alongside the build log. Fix path is to
  exclude data groups through gen_bank EXCL ranges after verifying each
  site against ROM bytes and trace coverage.

## Build outputs

- build holds snip, C output and logs. It is gitignored and stays local.
