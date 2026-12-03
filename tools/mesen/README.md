# tools/mesen -- headless Mesen oracle

Independent cross-check runner around `../../../work/mesen-wasm/mesen.js`
(Minimal libretro frontend; see `work/mesen-wasm-frontend.cpp` for the shim
source and pad-bit contract). Boots a ROM, feeds a run-list tape, steps N
frames, dumps comparable state. Used to settle engine-vs-tracer disputes
with real Nintendo-accurate hardware behavior as the tiebreak.

## Runner

`node mesen-run.cjs --rom <nes> --tape <run-list> --till <frames> [opts]`

Tape format = cv2trace/engine run-lists: lines `fr mask` (decimal or
`0x`-hex mask, `#` comments ok). First line is the INITIAL pad state
held from frame 0. Mask bits = NES controller bits, passed straight to
`mesen_setpad`: A=0x01 B=0x02 Select=0x04 Start=0x08 Up=0x10 Down=0x20
Left=0x40 Right=0x80.

Options:

- `--mesen-dir DIR` (default `../../../work/mesen-wasm` from this dir)
- `--out PREFIX`: writes `PREFIX.json` (summary + track + early),
  `PREFIX.hashes` (u32le framebuffer hash per frame),
  `PREFIX.ram<fr>` (raw 2KB RAM snaps, only with `--snap-every`)
- `--probe ADDRS`: hex csv RAM addrs in EARLY rows
  (default `53,54,348,3d8,446,748,2c,f1,f3,f5,82,119`)
- `--watch ADDRS`: hex csv RAM addrs; any change emits a TRACK point
  (default `748,2c,3d8,53,348,82`)
- `--early N` (default 32), `--track-every N` (default 100),
  `--snap-every N` (default 0 = off), `--write-pads PATH`

stdout: one `RESULT` json line (till, ms, hashChanges, frozenSince,
endHash), then `EARLY [f,pad,...probes,hash]` and
`TRACK [f,pad,...watch,hash]` lines.

## Limits (wasm build -- what Mesen can and cannot see)

Exposed: 2KB system RAM (`mesen_ram`), framebuffer XRGB8888
(`mesen_frame/fw/fh`), audio buffer, savestates, reset, cpu cycle
counter. NOT exposed: VRAM/PPU, CPU PC, mapper/window state. So: infer
progress via RAM (mode $748, transition $2C, scroll $348, Simon X
$53) + framebuffer hash (frozen hash = hung loop). Code coverage still
comes from cv2trace edges, never from here.
