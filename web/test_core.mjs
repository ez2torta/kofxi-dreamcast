// Prueba del núcleo web contra el pipeline de Python: arma el GDI en memoria y compara el SHA-256 de cada archivo con el de
// una carpeta armada por `make dc-gdi` (TEMPLATES=generated, sin portada ni Mad Gear, con el mismo 1ST_READ.BIN).
//   [LANG_GAME=en|es|ja] [FREEPLAY=0] node web/test_core.mjs <carpeta con las ROM> [carpeta GDI de Python armada con las mismas opciones]
// Sin la carpeta de Python solo comprueba ROM, descifrado y track04 del juego.
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { createHash } from "node:crypto";
import { openAsBlob } from "node:fs";
import { zipEntries } from "./zip.js";
import { identify, decryptRom, buildGdi, buildTrack04, patchLoaderConfig, loaderFns, GAMES, FN_NAMES, DEFAULT_FN, COIN_FN, FMEM, ROMS } from "./core.js";

// GAME=ngbc: lo mismo con el set de NGBC (sueltas o en .zip).
const here = dirname(fileURLToPath(import.meta.url));
const [romDir, pyDir] = process.argv.slice(2);
if (!romDir) { console.log("uso: node web/test_core.mjs <roms> [gdi de python]"); process.exit(2); }

if (process.env.GAME === "ngbc") process.exit(await ngbc());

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
// ROM hackeada (como Mad Gear): un cambio fuera de las zonas de conversión se conserva y no exige el SHA del original.
const table = JSON.parse(readFileSync(join(here, "../dreamcast/gdi-from-rom/dc_conversion.json"), "utf8"));
{
  const fm = new Uint8Array(dec[FMEM]);
  fm[0x200] ^= 1;
  const img = await buildTrack04(fm, table);
  const refGame = await buildTrack04(dec[FMEM], table);
  const off = 0x200 - table.fmem_skip;
  let diffs = 0;
  for (let i = 0; i < refGame.length; i++) if (refGame[i] !== img[i]) { diffs++; if (i !== off) bad++; }
  if (diffs !== 1 || img[off] !== fm[0x200]) { bad++; console.log("FALLO: hack fuera de zona no se conservó"); }
  else console.log("OK: hack fuera de zona conservado y conversión aplicada");
  const z = table.zones[0];
  const badFm = new Uint8Array(dec[FMEM]);
  badFm[parseInt(z.addr, 16) - 0x8c010000 + table.fmem_skip] ^= 1;
  let rejected = false;
  try { await buildTrack04(badFm, table); } catch { rejected = true; }
  if (!rejected) { bad++; console.log("FALLO: hack incompatible con una zona no se rechazó"); }
  else console.log("OK: hack incompatible con una zona rechazado");
}
// Layout personalizado en el loader: el bloque web_cfg cambia solo lo necesario; los valores por defecto no cambian nada.
{
  const loader = new Uint8Array(readFileSync(join(here, "assets/1ST_READ.BIN")));
  const args = {
    dec, loader, table,
    ipBin: new Uint8Array(readFileSync(join(here, "assets/IP.BIN"))),
    nvramBase: new Uint8Array(readFileSync(join(here, "../dreamcast/gdi-from-rom/nvram_unlocked.bin"))),
    lang: process.env.LANG_GAME || "en", freeplay: process.env.FREEPLAY !== "0",
  };
  const hashOf = async (fs) => Promise.all(fs.map(async (f) => {
    const h = createHash("sha256"); f.parts.forEach((p) => h.update(p)); return h.digest("hex");
  }));
  const same = await buildGdi({ ...args, layout: { choice: [0, 0], custom: [Array(6).fill(DEFAULT_FN), Array(6).fill(DEFAULT_FN)] } });
  if ((await hashOf(same)).join() !== (await hashOf(files)).join()) { bad++; console.log("FALLO: layout por defecto cambió el disco"); }
  else console.log("OK: layout por defecto no cambia nada");
  const magic = Buffer.from("KOFXICFG");
  let pos = -1;
  const lb = Buffer.from(loader);
  for (let i = 0; i <= lb.length - 24; i++) {
    if (!lb.subarray(i, i + 8).equals(magic) || (lb[i + 8] !== 1 && lb[i + 8] !== 2)) continue;
    let s = 0; for (let j = 0; j < 23; j++) s += lb[i + j];
    if ((s & 255) === lb[i + 23]) pos = i;
  }
  const custom = await buildGdi({ ...args, layout: { choice: [8, 9], custom: [[0, 1, 2, 3, 4, FN_NAMES.indexOf("NONE")], Array(6).fill(DEFAULT_FN)] } });
  const t4a = files.find((f) => f.name === "track04.iso").parts[0];
  const t4c = custom.find((f) => f.name === "track04.iso").parts[0];
  let sum = 0; for (let i = 0; i < 23; i++) sum += t4c[pos + i];
  let outside = 0;
  for (let i = 0; i < t4a.length; i++) if (t4a[i] !== t4c[i] && (i < pos || i >= pos + 24)) outside++;
  const ok = pos >= 0 && t4c[pos + 9] === 8 && t4c[pos + 10] === 9 &&
    t4c.subarray(pos + 11, pos + 17).join() === "0,1,2,3,4," + loaderFns(loader).indexOf("NONE") && (sum & 255) === t4c[pos + 23] && outside === 0;
  if (!ok) { bad++; console.log("FALLO: parche de layout personalizado incorrecto"); }
  else console.log("OK: layout personalizado parcheado en el loader");
}
// Bloque web_cfg versión 1 (loader anterior a las hotkeys) y 2, sobre binarios sintéticos.
{
  const mk = (ver, stock) => {
    const b = new Uint8Array(64); b.set(Buffer.from("KOFXICFG"), 20); b[28] = ver; b.fill(stock, 31, 43);
    b[43] = b.subarray(20, 43).reduce((s, x) => s + x, 0) & 255; return b;
  };
  const all = [[5, 6, 7, 8, COIN_FN, 4], Array(6).fill(DEFAULT_FN)], check = (c, m) => { if (!c) { bad++; console.log("FALLO: " + m); } };
  const v2 = patchLoaderConfig(mk(2, 11), { choice: [8, 0], custom: all });
  check(v2.subarray(31, 37).join() === "5,6,7,8,9,4" && v2.subarray(37, 43).every((x) => x === 11), "versión 2: hotkeys y COIN");
  check((v2.subarray(20, 43).reduce((s, x) => s + x, 0) & 255) === v2[43], "versión 2: suma");
  let rejected = false;
  try { patchLoaderConfig(mk(1, 6), { choice: [8, 0], custom: all }); } catch { rejected = true; }
  check(rejected, "versión 1 debía rechazar las funciones nuevas");
  const v1 = patchLoaderConfig(mk(1, 6), { choice: [8, 0], custom: [[0, 1, 2, 3, 4, FN_NAMES.indexOf("NONE")], Array(6).fill(DEFAULT_FN)] });
  check(v1.subarray(31, 43).join() === "0,1,2,3,4,5,6,6,6,6,6,6", "versión 1: numeración antigua");
  console.log("bloque web_cfg del loader publicado: " + (loaderFns(new Uint8Array(readFileSync(join(here, "assets/1ST_READ.BIN")))).includes("COIN") ? "con" : "sin") + " hotkeys/COIN");
}
console.log(bad ? "FAIL" : pyDir ? "PASS: idéntico al GDI de Python" : "PASS (sin comparar con Python)");
process.exit(bad ? 1 : 0);

async function ngbc() {
  const g = GAMES.ngbc, dec = {}, read = (...p) => new Uint8Array(readFileSync(join(here, ...p)));
  const take = async (name, buf) => { const s = await identify(buf); if (s?.game === "ngbc") { dec[s.name] = await decryptRom(s, buf); console.log("OK", name, "->", s.name); } };
  for (const f of readdirSync(romDir)) {
    const p = join(romDir, f);
    if (!statSync(p).isFile()) continue;
    if (f.toLowerCase().endsWith(".zip")) for (const e of await zipEntries(await openAsBlob(p))) await take(f + " › " + e.name, await e.read());
    else await take(f, new Uint8Array(readFileSync(p)));
  }
  const missing = g.roms.filter((r) => !dec[r.name]).map((r) => r.name);
  if (missing.length) { console.log("FALTAN:", missing.join(", ")); return 1; }
  const freeplay = process.env.FREEPLAY !== "0";
  const args = { game: "ngbc", dec, freeplay, ipBin: read("assets/ngbc/IP.BIN"), loader: read("assets/ngbc/1ST_READ.BIN"),
    table: JSON.parse(readFileSync(join(here, "../dreamcast/games/ngbc/receita.json"), "utf8")), nvramBase: read("../dreamcast/games/ngbc/nvram.bin") };
  const files = await buildGdi(args);
  let bad = 0;
  const hash = (b) => { const h = createHash("sha256"); b.forEach((p) => h.update(p)); return h.digest("hex"); };
  for (const f of files) {
    const mine = hash(f.parts), ok = !pyDir || mine === hash([readFileSync(join(pyDir, f.name))]);
    bad += !ok;
    console.log("%s %s %d B %s", ok ? (pyDir ? "IGUAL" : "    ") : "DISTINTO", f.name.padEnd(12), f.size, mine);
  }
  // el layout elegido en la página cambia solo el bloque web_cfg del loader
  const c = freeplay ? 0 : g.coinLayout, stock = Array(6).fill(DEFAULT_FN);
  const same = await buildGdi({ ...args, layout: { choice: [c, c], custom: [stock, stock] } });
  if (hash(same[4].parts) !== hash(files[4].parts)) { bad++; console.log("FALLO: el layout por defecto cambió el disco"); }
  const custom = await buildGdi({ ...args, layout: { choice: [9, 10], custom: [[5, 6, 7, 8, COIN_FN, 4], stock] } });
  const a = files[4].parts[0], b = custom[4].parts[0], d = [];
  for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) d.push(i);
  if (!d.length || d.at(-1) - d[0] >= 24) { bad++; console.log("FALLO: parche de layout personalizado incorrecto"); }
  let rejected = false;
  try { await buildGdi({ ...args, layout: { choice: [11, 0], custom: [stock, stock] } }); } catch { rejected = true; }
  if (!rejected) { bad++; console.log("FALLO: aceptó un layout inexistente"); }
  try { rejected = false; loaderFns(args.loader, "kofxi"); } catch { rejected = true; }
  if (!rejected) { bad++; console.log("FALLO: el loader de NGBC pasó por el de KOF XI"); }
  console.log(bad ? "FAIL" : pyDir ? "PASS: idéntico al GDI de Python" : "PASS (sin comparar con Python)");
  return bad ? 1 : 0;
}
