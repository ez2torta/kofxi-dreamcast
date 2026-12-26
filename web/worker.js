// Worker: identifica, descifra y arma el disco fuera del hilo de la página. Nada sale del navegador.
import { identify, decryptRom, buildGdi, GAMES, FMEM, FMEM_SPEC } from "./core.js";
import { zipEntries, crc32 } from "./zip.js";

const sets = Object.fromEntries(Object.keys(GAMES).map((g) => [g, { dec: {}, meta: {} }]));     // un set por juego
const sizes = new Set(Object.values(GAMES).flatMap((g) => g.roms.map((r) => r.size)));
const post = (type, data = {}) => postMessage({ type, ...data });

async function consider(name, size, read) {
  if (!sizes.has(size)) return;                     // ni 8 ni 32 MiB: no es del set
  post("log", { key: "checking", arg: name });
  const buf = await read();
  const spec = await identify(buf);
  if (!spec) {
    // Una fmem1 hackeada (p. ej. Mad Gear) no coincide con el SHA-256 original: se prueba por cabecera.
    if (buf.length !== FMEM_SPEC.size) { post("log", { key: "notMatch", arg: name }); return; }
    let d;
    try { d = await decryptRom({ ...FMEM_SPEC, hacked: true }, buf); }
    catch { post("log", { key: "notMatch", arg: name }); return; }
    const { dec, meta } = sets.kofxi;
    if (dec[FMEM] && meta[FMEM] && meta[FMEM].hacked) return;
    dec[FMEM] = d; meta[FMEM] = { hacked: true };
    post("rom", { game: "kofxi", name: FMEM, state: "hacked" });
    return;
  }
  const { dec, meta } = sets[spec.game];
  if (dec[spec.name]) return;                       // si ya había una fmem1 hackeada, se conserva
  post("rom", { game: spec.game, name: spec.name, state: "decrypting" });
  dec[spec.name] = await decryptRom(spec, buf);
  meta[spec.name] = { hacked: false };
  post("rom", { game: spec.game, name: spec.name, state: "ok" });
}

async function addFiles(files) {
  for (const f of files) {
    const head = new Uint8Array(await f.slice(0, 4).arrayBuffer());
    if (head[0] === 0x50 && head[1] === 0x4b && head[2] === 3 && head[3] === 4) {
      for (const e of await zipEntries(f)) await consider(f.name + " › " + e.name, e.size, () => e.read());
    } else {
      await consider(f.name, f.size, async () => new Uint8Array(await f.arrayBuffer()));
    }
  }
  post("ready", { have: Object.fromEntries(Object.entries(sets).map(([g, s]) => [g, Object.keys(s.dec).length])) });
}

async function build({ game, lang, freeplay, layout }) {
  const g = GAMES[game], { dec, meta } = sets[game];
  const get = async (p) => { const r = await fetch(new URL(p, import.meta.url)); if (!r.ok) throw new Error(p + ": HTTP " + r.status); return r; };
  post("log", { key: "assembling" });
  const [ipBin, loader, table, nvramBase] = await Promise.all([
    get(g.assets + "IP.BIN").then((r) => r.arrayBuffer()).then((b) => new Uint8Array(b)),
    get(g.assets + "1ST_READ.BIN").then((r) => r.arrayBuffer()).then((b) => new Uint8Array(b)),
    get(g.assets + g.conversion).then((r) => r.json()),
    get(g.assets + g.nvram).then((r) => r.arrayBuffer()).then((b) => new Uint8Array(b)),
  ]);
  const files = await buildGdi({ game, dec, ipBin, loader, table, nvramBase, lang, freeplay, layout });
  post("log", { key: "checksum" });
  for (const f of files) f.crc = crc32(f.parts);
  const buffers = [...new Set(files.flatMap((f) => f.parts.map((p) => p.buffer)))];
  for (const k of Object.keys(dec)) delete dec[k];  // los buffers pasan a la página
  for (const k of Object.keys(meta)) delete meta[k];
  postMessage({ type: "done", game, files }, buffers);
}

onmessage = async ({ data }) => {
  try {
    if (data.type === "add") await addFiles(data.files);
    else if (data.type === "build") await build(data);
  } catch (e) {
    post("error", { message: String(e && e.message || e) });
  }
};
