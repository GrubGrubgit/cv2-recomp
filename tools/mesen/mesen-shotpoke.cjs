#!/usr/bin/env node
// Dump framebuffer PNG-source frames while running a tape (see mesen-run.cjs).
// usage: node mesen-shot.cjs --rom NES --tape TAPE --frames 15000,15900 --out PREFIX
const fs = require("fs");
const path = require("path");
function argVal(n, d) { const i = process.argv.indexOf(n); return i >= 0 && i + 1 < process.argv.length ? process.argv[i+1] : d; }
async function main() {
  const romPath = argVal("--rom", null), tapePath = argVal("--tape", null);
  const frames = argVal("--frames", "").split(",").map(function(x){return parseInt(x,10);}).filter(function(x){return x>0;}).sort(function(a,b){return a-b;});
  const out = argVal("--out", null);
  const mesenDir = argVal("--mesen-dir", path.resolve(__dirname, "..", "..", "..", "work", "mesen-wasm"));
  if (!romPath || !tapePath || !frames.length || !out) { console.error("usage: --rom NES --tape TAPE --frames f1,f2 --out PREFIX"); process.exit(2); }
  const till = frames[frames.length-1] + 5;
  const runs = [];
  for (const ln of fs.readFileSync(tapePath, "utf8").split("\n")) {
    const t = ln.trim(); if (!t || t[0] === "#") continue;
    const p = t.split(/\s+/); if (p.length < 2) continue;
    const fr = parseInt(p[0], 10), mk = parseInt(p[1], 16);
    if (!isNaN(fr) && !isNaN(mk)) runs.push([fr, mk]);
  }
  runs.sort(function(a,b){return a[0]-b[0];});
  const pokeArg = argVal("--poke", null);
  const pokes = [];
  if (pokeArg) for (const spec of pokeArg.split(",")) {
    const m = spec.trim().split(":");
    if (m.length === 3) pokes.push([parseInt(m[0], 10), parseInt(m[1], 16), parseInt(m[2], 16)]);
  }
  pokes.sort(function (a, b) { return a[0] - b[0]; });
  let pokeIdx = 0;
  const pads = new Uint8Array(till); let cur = runs.length ? runs[0][1] & 0xff : 0, ri = 0;
  for (let f = 0; f < till; f++) { while (ri+1 < runs.length && runs[ri+1][0] <= f) { ri++; cur = runs[ri][1] & 0xff; } pads[f] = cur; }
  const createMesen = require(path.join(mesenDir, "mesen.js"));
  const mod = await createMesen({ locateFile: function(f){ return path.join(mesenDir, f); } });
  const rom = fs.readFileSync(romPath);
  const rp = mod._malloc(rom.length); mod.HEAPU8.set(rom, rp);
  const nm = Buffer.from("game.nes"); const np = mod._malloc(64);
  mod.HEAPU8.set(nm, np); mod.HEAPU8[np+nm.length] = 0;
  if (!mod._mesen_boot(rp, rom.length, np)) throw new Error("boot-fail");
  let fi = 0;
  for (let f = 0; f < till; f++) {
    while (pokeIdx < pokes.length && pokes[pokeIdx][0] === f) {
      mod.HEAPU8[mod._mesen_ram() + pokes[pokeIdx][1]] = pokes[pokeIdx][2] & 255;
      pokeIdx = pokeIdx + 1;
    }
    mod._mesen_setpad(pads[f]); mod._mesen_run();
    if (fi < frames.length && f === frames[fi]) {
      const fp = mod._mesen_frame();
      const w = mod.HEAPU32.subarray(fp>>2, (fp>>2)+256*240);
      fs.writeFileSync(out + ".f" + f + ".rgb", Buffer.from(w.buffer.slice(w.byteOffset, w.byteOffset + w.length*4)));
      console.log("dumped frame " + f);
      fi++;
    }
  }
  console.log("SHOT-DONE");
}
main().catch(function(e){ console.error("SHOT-ERR " + ((e&&e.stack)||e)); process.exit(1); });
