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
