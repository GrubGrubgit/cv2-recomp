ls=open("tapes/newarea10.tape").read().splitlines()
o=open("tapes/e26delay430.tape","w")
for ln in ls:
    p=ln.split()
    w=int(p[0])
    v=p[1]
    if w>=12960:
        w+=430
    o.write(str(w)+" "+v+chr(10))
o.close()
print("wrote")
