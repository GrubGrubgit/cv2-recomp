import sys
src = open("lift.py").read()
sq = chr(39)
dq = chr(34)
n = chr(10)
anc1 = "L9E7E eats return via PLA/PLA + JMP-ind: noreturn consuming trampoline like C5BB"
assert anc1 in src
t1 = "# C5BB data-return sites: (lift banknum, JSR site) -> continuation C symbol."
t2 = "# Caller pushes a 2-byte data address, JSRs the consuming trampoline; the"
t3 = "# target subtree RTSes to the data address (ROM stack), so the lift must"
t4 = "# continue there (not noreturn-tailcall). b3 $81BC pushes data for $81E4"
t5 = "# (LDX#0, JMP DD2A - the slot-0 installer)."
t6 = "TRAMPOLINE_DATARET = {(3, " + "0x" + "81BC" + "): " + sq + "b3_entry_81E4" + sq + "}"
new1 = t1 + n + t2 + n + t3 + n + t4 + n + t5 + n + t6
src = src.replace(anc1, anc1 + n + new1, 1)
open("lift.py", "w").write(src)
print("part1 ok")
