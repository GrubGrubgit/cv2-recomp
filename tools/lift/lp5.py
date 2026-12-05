L = open("lift.py").read().splitlines(True)
M1 = next(i for i,Ln in enumerate(L) if "# Data-return trampoline site" in Ln)
M2 = next(i for i,Ln in enumerate(L) if "if ((7 if (_a0" in Ln)
seg = L[M1:M2]
print(repr(seg[0]), repr(seg[-1]))
del L[M1:M2]
E = next(i for i,Ln in enumerate(L) if "_dret = TRAMPOLINE_DATARET.get" in Ln)
L[E:E] = seg
open("lift.py", "w").writelines(L)
print("fixed")
