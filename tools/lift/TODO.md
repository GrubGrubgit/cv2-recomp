# Lift port TODO (stage 2)

Port from ng-recomp/tools/lift after cv2-disasm mining + cv2trace:
lift.py (bank -> C), gen_addr.py/gen_bank.py, mkpilot.sh,
runtime.h (NES HW model: MMC1 window + fixed bank7 + NMI/pad/PPU;
game vectors C046/FFD0/C096), vec-base.txt (JMP-indirect sites).
Do NOT copy ng lift.py verbatim -- dispatch shapes differ.
