# CV2 static survey 2026-12-03 (unseeded rebuild)

Base discovery: b0 15.0% b1 15.0% b2 0.0% b3 13.8% b4 9.0%
b5 0.0% b6 0.0% b7 59.3%. Eng twin: b0 16.2% b1 19.2% b2 0.0%
b3 21.8% b4 9.7% b5 3.3% b6 8.7% b7 55.9%.

ind-jmp=0 in ALL banks both variants: computed dispatch is via
tables/RTS trampolines in undiscovered code (same signature as NG
pre-mining). Static MMC1-area writes: base b0=4 b1=1 b4=1 b7=5;
eng b0=4 b1=1 b4=1 b6=2 b7=8. jsr counts base: 81/76/0/70/19/0/0/384;
eng: 94/92/0/151/22/2/26/364.

Banks 2/5/6 (base) are data-dark; eng lights b5/b6 (text engine).
Bank 7 (~56-59%) is the fixed-bank core: vectors C046/FFD0/C096.
Next: mining stage for dispatch tables + fixed-bank targets.
