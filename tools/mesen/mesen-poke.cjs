#!/usr/bin/env node
// tools/mesen/mesen-run.cjs -- headless Mesen oracle: boot a ROM, feed a
// run-list tape, step N frames, dump comparable state (RAM probes,
// framebuffer hashes, RAM snaps).
//
// usage:
//   node mesen-run.cjs --rom <nes> --tape <run-list> --till <frames> [opts]
//
// Tape: lines "fr mask" (decimal or 0x-hex mask, # comments, blanks ok).
// First line is the INITIAL pad state (held from frame 0). Later lines
// switch the held mask at that frame. Mask bits = NES controller bits:
// A=0x01 B=0x02 Select=0x04 Start=0x08 Up=0x10 Down=0x20 Left=0x40 Right=0x80
// (identical to cv2trace/engine run-list tapes; passed straight through).
//
// Outputs (stdout): RESULT <json> + EARLY/TRACK lines.
// With --out PREFIX: PREFIX.json (summary+track+early), PREFIX.hashes
// (u32le framebuffer hash per frame), PREFIX.ram<fr> (raw 2KB RAM snaps).
//
// Cross-check infrastructure (engine/tracer independent oracle), not a
// replacement for tracer edges: this wasm build exposes only the 2KB
// system RAM, framebuffer, audio and savestates -- no VRAM, no CPU PC.
// Bank/window state is NOT visible; infer progress via RAM (mode,
// scroll, transition type) + framebuffer hash (frozen = hung loop).
const fs = require("fs");
const path = require("path");

function argVal(name, def) {
  const i = process.argv.indexOf(name);
  return i >= 0 && i + 1 < process.argv.length ? process.argv[i + 1] : def;
}

function parseList(s, def) {
  if (s == null) return def;
  return s.split(",").map(function (x) { return parseInt(x.trim(), 16); }).filter(function (x) { return !isNaN(x); });
}

async function main() {
  const romPath = argVal("--rom", null);
  const tapePath = argVal("--tape", null);
  const till = parseInt(argVal("--till", "0"), 10);
  if (!romPath || !tapePath || !(till > 0)) {
    console.error("usage: node mesen-run.cjs --rom <nes> --tape <run-list> --till <frames> [opts]");
    console.error("opts: --mesen-dir DIR --out PREFIX --probe ADDRS(hex,csv) --watch ADDRS");
    console.error("      --early N --track-every N --snap-every N --write-pads PATH");
    process.exit(2);
  }
  const mesenDir = argVal("--mesen-dir", path.resolve(__dirname, "..", "..", "..", "work", "mesen-wasm"));
  const outPrefix = argVal("--out", null);
  const probe = parseList(argVal("--probe", null), [0x53, 0x54, 0x348, 0x3d8, 0x446, 0x748, 0x2c, 0xf1, 0xf3, 0xf5, 0x82, 0x119]);
  const watch = parseList(argVal("--watch", null), [0x748, 0x2c, 0x3d8, 0x53, 0x348, 0x82]);
  const earlyN = parseInt(argVal("--early", "32"), 10);
  const trackEvery = parseInt(argVal("--track-every", "100"), 10);
  const snapEvery = parseInt(argVal("--snap-every", "0"), 10);
  const padsOut = argVal("--write-pads", null);
  const pokeArg = argVal("--poke", null);
  const pokes = [];
  if (pokeArg) for (const spec of pokeArg.split(",")) {
    const m = spec.trim().split(":");
    if (m.length === 3) pokes.push([parseInt(m[0], 10), parseInt(m[1], 16), parseInt(m[2], 16)]);
  }
  pokes.sort(function (a, b) { return a[0] - b[0]; });

  const runs = [];
  const lines = fs.readFileSync(tapePath, "utf8").split("\n");
  for (const ln of lines) {
    const t = ln.trim();
    if (!t || t[0] === "#") continue;
    const parts = t.split(/\s+/);
    if (parts.length < 2) continue;
    const fr = parseInt(parts[0], 10);
    const mk = parseInt(parts[1], 16);
    if (isNaN(fr) || isNaN(mk)) continue;
    runs.push([fr, mk]);
  }
  runs.sort(function (a, b) { return a[0] - b[0]; });
  const pads = new Uint8Array(till);
  let cur = runs.length ? runs[0][1] & 0xff : 0;
  let ri = 0;
  for (let f = 0; f < till; f++) {
    while (ri + 1 < runs.length && runs[ri + 1][0] <= f) { ri++; cur = runs[ri][1] & 0xff; }
    pads[f] = cur;
  }
  if (padsOut) fs.writeFileSync(padsOut, pads);

  const createMesen = require(path.join(mesenDir, "mesen.js"));
  const mod = await createMesen({ locateFile: function (f) { return path.join(mesenDir, f); } });
  const rom = fs.readFileSync(romPath);
  const rp = mod._malloc(rom.length);
  mod.HEAPU8.set(rom, rp);
  const nm = Buffer.from("game.nes");
  const np = mod._malloc(64);
  mod.HEAPU8.set(nm, np);
  mod.HEAPU8[np + nm.length] = 0;
  if (!mod._mesen_boot(rp, rom.length, np)) throw new Error("boot-fail " + romPath);

  const early = [];
  const track = [];
  const hashes = new Uint32Array(till);
  const snaps = [];
  let prevH = 0, hashChanges = 0, frozenSince = 0;
  let prevWatch = null;
  const t0 = Date.now();
  let pokeIdx = 0;
  for (let f = 0; f < till; f++) {
    mod._mesen_setpad(pads[f]);
    mod._mesen_run();
    const fp = mod._mesen_frame();
    const w = mod.HEAPU32.subarray(fp >> 2, (fp >> 2) + 256 * 240);
    let x = 0;
    for (let i = 0; i < w.length; i += 61) x = (((x * 31) + (w[i] & 0xffffff)) >>> 0);
    hashes[f] = x >>> 0;
    if (f > 0 && x !== prevH) { hashChanges++; frozenSince = f; }
    prevH = x;
    const q = mod._mesen_ram(), m = mod.HEAPU8;
    while (pokeIdx < pokes.length && pokes[pokeIdx][0] === f) {
      m[q + pokes[pokeIdx][1]] = pokes[pokeIdx][2] & 255;
      pokeIdx = pokeIdx + 1;
    }
    if (f < earlyN) {
      const row = [f, pads[f]];
      for (const a of probe) row.push(m[q + a]);
      row.push(x >>> 0);
      early.push(row);
    }
    const wv = watch.map(function (a) { return m[q + a]; });
    let changed = prevWatch === null;
    if (!changed) for (let i = 0; i < wv.length; i++) if (wv[i] !== prevWatch[i]) { changed = true; break; }
    if (changed || (trackEvery > 0 && f % trackEvery === 0)) track.push([f, pads[f]].concat(wv, [x >>> 0]));
    prevWatch = wv;
    if (snapEvery > 0 && f % snapEvery === 0) {
      const rs = mod._mesen_ramsize();
      snaps.push({ f: f, data: Buffer.from(mod.HEAPU8.slice(q, q + rs)) });
    }
  }
  const ms = Date.now() - t0;
  const summary = {
    rom: path.basename(romPath), tape: path.basename(tapePath), till: till, ms: ms,
    hashChanges: hashChanges, frozenSince: frozenSince,
    endHash: "0x" + (hashes[till - 1] >>> 0).toString(16),
    probe: probe.map(function (a) { return "0x" + a.toString(16); }),
    watch: watch.map(function (a) { return "0x" + a.toString(16); }),
    track: track, early: early
  };
  if (outPrefix) {
    fs.writeFileSync(outPrefix + ".json", JSON.stringify(summary));
    fs.writeFileSync(outPrefix + ".hashes", Buffer.from(hashes.buffer));
    for (const s of snaps) fs.writeFileSync(outPrefix + ".ram" + s.f, s.data);
  }
  console.log("RESULT " + JSON.stringify({ rom: summary.rom, till: till, ms: ms, hashChanges: hashChanges, frozenSince: frozenSince, endHash: summary.endHash, trackPoints: track.length }));
  for (const row of early) console.log("EARLY " + JSON.stringify(row));
  for (const tp of track) console.log("TRACK " + JSON.stringify(tp));
}

main().catch(function (e) { console.error("MESEN-RUN-ERR " + ((e && e.stack) || e)); process.exit(1); });
