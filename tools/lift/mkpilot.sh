#!/bin/sh
# mkpilot.sh -- CV2 static-lift pilot: banks 0+1+3+4+7 to one TU.
# pass 1: per-bank snips (VEC only). pass 2: combined ADDRMAP/PROV.
# pass 3: final lifts with cross-bank resolution. Then concatenate.
# Run from tools/lift/. Layout: def7cmrvqe/cv2-disasm + work/banks-cv.
set -e
cd $(dirname $0)
ROOT=$(cd ../../.. && pwd)
DIS=$ROOT/cv2-disasm
W=$ROOT/work/banks-cv
INFO=$DIS/info
VEC0=VEC:vec-cv0.txt
VEC1=VEC:vec-cv1.txt
VEC7=VEC:vec-cv7.txt
echo == pass 1: snips ==
python3 gen_bank.py $W/prg0_auto.s $INFO/prg0_auto.info 0 build/bank0.snip build/bank0.c $VEC0 > build/p1b0.log 2>&1
python3 gen_bank.py $W/prg1_auto.s $INFO/prg1_auto.info 1 build/bank1.snip build/bank1.c $VEC1 OVL:ovl-cv1.txt > build/p1b1.log 2>&1
python3 gen_bank.py $W/prg3_auto.s $INFO/prg3_auto.info 3 build/bank3.snip build/bank3.c > build/p1b3.log 2>&1
python3 gen_bank.py $W/prg4_auto.s $INFO/prg4_auto.info 4 build/bank4.snip build/bank4.c > build/p1b4.log 2>&1
python3 gen_bank.py $W/prg7_auto.s $INFO/prg7_auto.info 7 build/bank7.snip build/bank7.c $VEC7 > build/p1b7.log 2>&1
echo == addrmap/prov ==
python3 gen_addr.py build/addrmap.txt build/prov.txt build/bank0.snip 0 build/bank1.snip 1 build/bank3.snip 3 build/bank4.snip 4 build/bank7.snip 7
echo == pass 2: final ==
python3 gen_bank.py $W/prg0_auto.s $INFO/prg0_auto.info 0 build/bank0f.snip build/bank0f.c ADDRMAP:build/addrmap.txt PROV:build/prov.txt $VEC0 OVL:ovl-cv0.txt > build/p2b0.log
python3 gen_bank.py $W/prg1_auto.s $INFO/prg1_auto.info 1 build/bank1f.snip build/bank1f.c ADDRMAP:build/addrmap.txt PROV:build/prov.txt $VEC1 OVL:ovl-cv1.txt > build/p2b1.log
python3 gen_bank.py $W/prg3_auto.s $INFO/prg3_auto.info 3 build/bank3f.snip build/bank3f.c ADDRMAP:build/addrmap.txt PROV:build/prov.txt OVL:ovl-cv3.txt > build/p2b3.log
python3 gen_bank.py $W/prg4_auto.s $INFO/prg4_auto.info 4 build/bank4f.snip build/bank4f.c ADDRMAP:build/addrmap.txt PROV:build/prov.txt > build/p2b4.log
python3 gen_bank.py $W/prg7_auto.s $INFO/prg7_auto.info 7 build/bank7f.snip build/bank7f.c ADDRMAP:build/addrmap.txt PROV:build/prov.txt $VEC7 OVL:ovl-cv7.txt > build/p2b7.log
echo == gaps ==
grep -h UNHANDLED_GAP build/p2b*.log | sort | uniq -c | sort -rn | head -40
echo == trap counts ==
grep -c __builtin_trap build/bank0f.c build/bank1f.c build/bank3f.c build/bank4f.c build/bank7f.c
echo == combine ==
mkdir -p build/eng
cat build/bank0f.c build/bank1f.c build/bank3f.c build/bank4f.c build/bank7f.c > build/eng/combined.c
wc -c build/eng/combined.c
echo OK: build/eng/combined.c
