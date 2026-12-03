# CV2 (USA) -- recomp repo

Static recompilation of Castlevania II: Simon's Quest (USA)
(NES, mapper 1/MMC1) + English retranslation twin variant.
Scope: full integration, 1:1 parity.

ROMs (never committed; live at ../work/roms-new/):
- cv2-usa.nes (base, sha1 d6b96fd9...f7)
- cv2-eng-mm1-notrans.nes (canonical twin: Bisqwit 2.12.1.1, NTSC,
  English, MMC1, MAP off, SRAM off; sha1 17280cce...20)
Disassembly: ../cv2-disasm (both variants ROM-PARITY-OK).

Docs: HANDOFF.md (state + plan), SURVEY.md (static survey),
RE.md (RAM map + open questions). Tapes land with the engine stage.
tools/re/census.py: ROM byte census (ROMS dict points at CV2 pair).
tools/lift/: EMPTY until stage 2 -- lift.py/runtime.h port from
ng-recomp after disasm mining + tracer. See HANDOFF.
