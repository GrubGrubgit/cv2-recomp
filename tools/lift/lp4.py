L = open("lift.py").read().splitlines(True)
D = next(i for i,Ln in enumerate(L) if "# Data-return trampoline site" in Ln)
E = next(i for i,Ln in enumerate(L) if "_dret = TRAMPOLINE_DATARET.get" in Ln)
assert D > E
seg = L[D:E+3]
del L[D:E+3]
E2 = next(i for i,Ln in enumerate(L) if "_dret = TRAMPOLINE_DATARET.get" in Ln)
L[E2:E2] = seg
open("lift.py", "w").writelines(L)
print("moved")
