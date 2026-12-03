import sys, hashlib, math
from collections import Counter
W = "/data/data/com.termux/files/home/storage/AiAgent/def7cmrvqe/work/roms-new/"
ROMS = {"cv": W + "cv2-usa.nes", "cv-eng": W + "cv2-eng-mm1-notrans.nes"}
def split(rom):
    d = open(rom, "rb").read()
    assert d[:4] == bytes([0x4E, 0x45, 0x53, 0x1A]), rom
    prg_n, chr_n = d[4], d[5]
    prg = d[16:16+prg_n*16384]
    ch = d[16+prg_n*16384:16+prg_n*16384+chr_n*8192]
    return [prg[i*16384:(i+1)*16384] for i in range(prg_n)], [ch[i*4096:(i+1)*4096] for i in range(chr_n*2)]
def entropy(b):
    c = Counter(b); n = len(b)
    return -sum(v/n*math.log2(v/n) for v in c.values())
allchr = {}
for g, p in ROMS.items():
    prg, ch = split(p)
    print("== " + g + " PRG banks=" + str(len(prg)) + " CHR4k=" + str(len(ch)) + " ==")
    for i, b in enumerate(prg):
        c = Counter(b)
        apu = sum(1 for j in range(len(b)-2) if b[j] in (0x8D, 0x9D, 0x99) and b[j+2] == 0x40 and 0x00 <= b[j+1] <= 0x1F)
        mmc = sum(1 for j in range(len(b)-2) if b[j] in (0x8D, 0x9D) and b[j+2] in (0x80, 0xA0, 0xC0, 0xE0) and (b[j+1] & 0x1F) == 0 and b[j+2] >= 0x80)
        print("  b" + str(i) + ": ent=" + ("%.2f" % entropy(b)) + " zero=" + str(c[0]) + " ff=" + str(c[255]) + " jsr=" + str(c[32]) + " rts=" + str(c[96]) + " sta-mmc~" + str(mmc) + " sta-apu~" + str(apu))
    for i, s in enumerate(ch):
        allchr.setdefault(hashlib.md5(s).hexdigest()[:12], []).append(g + ":c" + str(i))
print("== shared CHR 4K slices (base vs redux) ==")
n = 0
for h, v in allchr.items():
    if len(set(x.split(":")[0] for x in v)) > 1:
        n += 1
print("shared slices:", n, "of 32")
print("done")
