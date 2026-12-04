import sys
from collections import Counter
C5D6 = 50646
C5BB = 50619
DD10 = 56592
c = Counter()
for path in sys.argv[1:]:
    f = open(path, "rb")
    last = 0
    tot = 0
    while True:
        d = f.read(33554432)
        if not d:
            break
        n = len(d) // 8
        tot += n
        for i in range(n):
            o = i * 8
            ty = d[o]
            if ty == 1:
                if d[o+3] == 187 and d[o+4] == 197:
                    last = (d[o+1] | (d[o+2] << 8)) + 3
            elif ty == 3:
                src = d[o+1] | (d[o+2] << 8)
                if src == C5D6 or src == DD10:
                    dst = d[o+3] | (d[o+4] << 8)
                    eb = 7
                    if dst < 49152:
                        eb = d[o+5]
                    c[(src, last, eb, dst)] += 1
    f.close()
    print("done", path, tot)
print("sites", len(c))
for k in sorted(c):
    print(k[0], hex(k[1]), k[2], hex(k[3]), c[k])
