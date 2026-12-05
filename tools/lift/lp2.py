import sys
src = open("lift.py").read()
sq = chr(39)
dq = chr(34)
n = chr(10)
anc2 = "in TRAMPOLINE_TAILCALLS:"
assert anc2 in src
i = src.index(anc2)
ls = src.rfind(n, 0, i) + 1
B = []
B.append("        # Data-return trampoline site (TRAMPOLINE_DATARET): regular call")
B.append("        # (the target subtree unwinds back to us in C, mirroring the ROM")
B.append("        # data-return), pop the data address it consumed, tail-jump to it.")
B.append("        _dret = TRAMPOLINE_DATARET.get((banknum, cur_addr)) if cur_addr is not None else None")
B.append("        if _dret is not None:")
B.append("            out.append(" + sq + "nmi_poll(" + dq + "%s" + dq + ");" + sq + " % _caller)")
B.append("            out.append(_jsrcyc)")
B.append("            for _l in _jsrpush: out.append(_l)")
B.append("            out.append(_callee + " + sq + "();" + sq + ")")
B.append("            out.append(" + sq + "S = (uint8_t)(S + 2);" + sq + ")")
B.append("            out.append(" + sq + "__attribute__((musttail)) return %s();" + sq + " % _dret)")
B.append("            last_op = " + sq + "jmp" + sq)
B.append("            if cur_addr is not None:")
B.append("                try:")
B.append("                    cur_addr += op_len(op, arg)")
B.append("                except AssertionError:")
B.append("                    cur_addr = None")
B.append("            continue")
B.append("")
block = n.join(B)
src = src[:ls] + block + src[ls:]
open("lift.py", "w").write(src)
print("part2 ok")
