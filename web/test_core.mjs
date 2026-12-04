// Prueba del núcleo web contra el pipeline de Python: arma el GDI en memoria y compara el SHA-256 de cada archivo con el de
// una carpeta armada por `make dc-gdi` (TEMPLATES=generated, sin portada ni Mad Gear, con el mismo 1ST_READ.BIN).
//   [LANG_GAME=en|es|ja] [FREEPLAY=0] node web/test_core.mjs <carpeta con las ROM> [carpeta GDI de Python armada con las mismas opciones]
// Sin la carpeta de Python solo comprueba ROM, descifrado y track04 del juego.
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { createHash } from "node:crypto";
import { identify, decryptRom, buildGdi, ROMS } from "./core.js";

const here = dirname(fileURLToPath(import.meta.url));
const [romDir, pyDir] = process.argv.slice(2);
if (!romDir) { console.log("uso: node web/test_core.mjs <roms> [gdi de python]"); process.exit(2); }

const t0 = Date.now(), dec = {};
for (const f of readdirSync(romDir)) {
  const p = join(romDir, f);
  if (!statSync(p).isFile()) continue;
  const buf = new Uint8Array(readFileSync(p));
  const spec = await identify(buf);
  if (spec) { dec[spec.name] = await decryptRom(spec, buf); console.log("OK", f, "->", spec.name); }
}
const missing = ROMS.filter((r) => !dec[r.name]).map((r) => r.name);
if (missing.length) { console.log("FALTAN:", missing.join(", ")); process.exit(1); }
console.log("descifrado en %d ms", Date.now() - t0);

const files = await buildGdi({
  dec,
  ipBin: new Uint8Array(readFileSync(join(here, "assets/IP.BIN"))),
  loader: new Uint8Array(readFileSync(join(here, "assets/1ST_READ.BIN"))),
  table: JSON.parse(readFileSync(join(here, "../dreamcast/gdi-from-rom/dc_conversion.json"), "utf8")),
  nvramBase: new Uint8Array(readFileSync(join(here, "../dreamcast/gdi-from-rom/nvram_unlocked.bin"))),
  lang: process.env.LANG_GAME || "en", freeplay: process.env.FREEPLAY !== "0",
});
let bad = 0;
for (const f of files) {
  const h = createHash("sha256"); f.parts.forEach((p) => h.update(p));
  const mine = h.digest("hex");
  let ref = "";
  if (pyDir) { const r = createHash("sha256"); r.update(readFileSync(join(pyDir, f.name))); ref = r.digest("hex"); }
  const ok = !pyDir || mine === ref;
  bad += !ok;
  console.log("%s %s %d B %s", ok ? (pyDir ? "IGUAL" : "    ") : "DISTINTO", f.name.padEnd(12), f.size, mine);
}
console.log(bad ? "FAIL" : pyDir ? "PASS: idéntico al GDI de Python" : "PASS (sin comparar con Python)");
process.exit(bad ? 1 : 0);
