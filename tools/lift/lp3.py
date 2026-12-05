L = open("lift.py").read().splitlines(True)
A = next(i for i,Ln in enumerate(L) if "# Consuming-trampoline tailcall" in Ln)
B = next(i for i,Ln in enumerate(L) if "_dret = TRAMPOLINE_DATARET.get" in Ln)
C = next(i for i,Ln in enumerate(L) if "in TRAMPOLINE_TAILCALLS:" in Ln)
assert A < B < C
L[A:C] = L[B:C] + L[A:B]
open("lift.py", "w").writelines(L)
print("reordered", A, B, C)
