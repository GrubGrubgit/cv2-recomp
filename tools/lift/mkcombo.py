import sys
src = open("build/eng/combined.c").read().split(chr(10))
out = []
for i, ln in enumerate(src):
    L = ln.strip()
    if i == 0:
        out.append(ln)
        out.append("static void engine_trap(const char *site);")
    elif L == chr(35)+"include "+chr(34)+"runtime.h"+chr(34):
        continue
    elif L == "static void b7_entry_D96F(void) { __builtin_trap(); }":
        continue
    else:
        out.append(ln.replace("__builtin_trap()", "engine_trap(__func__)"))
mainp = "../engine/engine_main.c"
main = open(mainp).read()
txt = chr(10).join(out).rstrip(chr(10)) + chr(10) + main
open("build/eng/combined_run.c", "w").write(txt)
print("wrote", len(txt.split(chr(10))), "lines")
