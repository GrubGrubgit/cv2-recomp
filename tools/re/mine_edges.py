# Mine tracer -e edge files into tentries/ (ty3 JMP-ind >=2, ty4 unmatched-RTS >=5).
# Usage: mine_edges.py <edgefile> <tentries-dir>  (idempotent; prints +N per bank)
# Edge rec: ty,src_lo,src_hi,dst_lo,dst_hi,winbank,fr_lo,fr_hi. Fixed bank (dst>=C000) -> 7.
import sys
from collections import Counter
edge_path, T = sys.argv[1], sys.argv[2]
d = open(edge_path, "rb").read()
c = Counter()
for i in range(len(d) // 8):
    o = i * 8
    ty = d[o]; dst = d[o+3] | (d[o+4] << 8)
    if ty == 3 or ty == 4:
        eb = 7 if dst >= 0xC000 else d[o+5]
        c[(ty, eb, dst)] += 1
for bk in range(8):
    f = "%s/prg%d.tentries" % (T, bk)
    try:
        cur = open(f).read().split()
    except Exception:
        cur = []
    s = set(cur)
    new = sorted("%04X" % dst for (ty, eb, dst), k in c.items()
                 if eb == bk and k >= (2 if ty == 3 else 5) and "%04X" % dst not in s)
    if new:
        open(f, "w").write(" ".join(cur + new))
    print("bank%d: +%d%s" % (bk, len(new), (" = " + " ".join(new)) if new else ""))
print("recs=%d" % (len(d) // 8), file=sys.stderr)
