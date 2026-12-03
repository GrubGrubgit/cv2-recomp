import sys,glob
from collections import Counter
T=sys.argv[-1]
files=sys.argv[1:-1]
c=Counter()
tot=0
for ep in files:
 print("scan",ep,flush=True)
 f=open(ep,"rb")
 while True:
  d=f.read(1<<20)
  if not d: break
  assert len(d)%8==0
  tot+=len(d)//8
  import struct
  n=len(d)//8
  for i in range(n):
   o=i*8; ty=d[o]; dst=d[o+3]|(d[o+4]<<8)
   if ty==3 or ty==4:
    eb=7 if dst>=49152 else d[o+5]
    c[(ty,eb,dst)]+=1
 f.close()
for bk in range(8):
 f="%s/prg%d.tentries"%(T,bk)
 try: cur=open(f).read().split()
 except Exception: cur=[]
 s=set(cur)
 new=sorted("%04X"%dst for (ty,eb,dst),k in c.items() if eb==bk and k>=(2 if ty==3 else 5) and "%04X"%dst not in s)
 if new: open(f,"w").write(" ".join(cur+new))
 print("bank%d: +%d%s"%(bk,len(new),(" = "+" ".join(new)) if new else ""),flush=True)
print("recs=%d"%tot)
