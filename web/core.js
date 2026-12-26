// Núcleo del builder web: mismo resultado que `make dc-gdi` con TEMPLATES=generated y DC_DRIVER=megavolt.
// Sin dependencias ni DOM: corre en el navegador (worker) y en Node (pruebas). Todo trabaja sobre Uint8Array.
// Fuentes de referencia: src/aw_crypto.py, src/kofxi_tool.py, dreamcast/gdi-from-rom/{roms,dc_conversion,gen_templates,assemble}.py,
// dreamcast/loader/make_gdi.py. Si cambia alguno, cambia esto y vuelve a correr web/test_core.mjs.

// ---- ROM (src/kofxi_tool.py) ----
export const KEY = 0xd3;
export const ROMS = [
  ["ax3201p01.fmem1", 0x00000000, 0x0800000, "4131ec97f94f5311f40888342436b8aec59ee98e9359d971cf0f8a4a2543db39", "6374d8cf90ff81c6c93475b1a24a27fa1e1be6460ba21337bd4f182de5cc9657"],
  ["ax3201m01.mrom1", 0x02000000, 0x2000000, "2dffe80f337b51ddc1e7fde402e05415a4f840f1ccf785a293fbb176edcc0c59", "b01f6c9aa008857e8ec61d3946e3381f6d061d76f5981b202daff834f531abbc"],
  ["ax3202m01.mrom2", 0x04000000, 0x2000000, "85c262d9d531f54c8bbd9b22057c0e3cd1a3911ad6b60546021be154344d0f53", "e35fa0be1be86bae932d8c97e035e27b9940dd9e7305284666e167d1f1ad7abd"],
  ["ax3203m01.mrom3", 0x06000000, 0x2000000, "cc3547f1001f87858069ccf4f37ec1909feaf5d29cdc6d645fec57250253120a", "a757f2673f36da7ee1b5a9ab5437d4e998b6b4108811df5f7cf958bd29a11696"],
  ["ax3204m01.mrom4", 0x0a000000, 0x2000000, "9359c6af59ae5b0bbecc0d63f37934baa9d1eb29c4cd59792809c571708477b8", "0e0d7dd02d1582faf277f9446197b9f748145aec3f783d061d3d65a4e41dc03f"],
  ["ax3205m01.mrom5", 0x0c000000, 0x2000000, "e7c6289c9c0f19dc31479b97a023eb6f2ab51b8201dbb81d619ee64ca4dd8749", "aea526fb086e863674908e6a2cc16d61b537f71395f8203ebd5ef210584b698e"],
  ["ax3206m01.mrom6", 0x0e000000, 0x2000000, "dcef894f4de4728bcda786a28af72326d3b619cb804e9643bae055f92a091862", "8564eefe87826b31fb5c683daeadca9664f356e9ea21bfd3c2cec34d026d7497"],
  ["ax3207m01.mrom7", 0x12000000, 0x2000000, "9fdb926d069b7d13b1e82a3e0ea1a11a2000a65c4bb0b2792f3c4e65444be702", "12f4d36453fb73acb80bdc9dedf8a7bdb113ec449c8605d50c786ed09e1e1f92"],
].map(([name, offset, size, sha256, decSha256]) => ({ name, offset, size, sha256, decSha256, game: "kofxi" }));
export const FMEM = "ax3201p01.fmem1";
export const FMEM_SPEC = ROMS.find((r) => r.name === FMEM);
// Orden de presets y botones en layer_data.h (loader); mantener sincronizado si cambia layouts.json.
export const LAYOUT_NAMES = ["JAPAN", "CHILE", "NEOGEO-CD", "MEXICO", "GUILTY-GEAR", "MEXICO-2", "KOREA", "KOREA-2"];
export const CUSTOM_BTNS = ["A", "B", "X", "Y", "C", "Z"];
// Funciones en el orden de layer_data.h (gen_layer_header.py). Un loader compilado antes de las hotkeys lleva el bloque web_cfg
// versión 1, con otra numeración y sin las funciones nuevas: loaderFns() dice cuáles admite el binario que se va a usar.
export const FN_NAMES = ["LP", "HP", "LK", "HK", "E", "HP+LP", "HK+LK", "LP+LK", "HP+HK", "COIN", "NONE", "STOCK"];
export const DEFAULT_FN = FN_NAMES.indexOf("STOCK");
export const COIN_FN = FN_NAMES.indexOf("COIN");
const WEB_CFG_FNS = { 1: ["LP", "HP", "LK", "HK", "E", "NONE", "STOCK"], 2: FN_NAMES };

// NeoGeo Battle Coliseum: SHA-256 de dreamcast/games/ngbc/receita.json (cifradas) y del resultado descifrado. El descifrado solo depende
// de la posición módulo 128 KiB, así que todas pueden empezar en 0.
const NGBC_ROMS = [
  ["ax3301p01.fmem1", 0, 0x0800000, "db3640577bde457e40cd8dc6dfafd3bdda461f7c24caabdfa0138ca2f9ac279a", "228baf98f07371bb959aac83dad184dcd1097b2074f3a2b4281e39ae209f85e1"],
  ["ax3301m01.mrom1", 0, 0x2000000, "1bb25d19f926e85e624247bee0432878c01cd23e7ac3913e1778588f58a35933", "3444ce9511ae70acea5754e51c5a7d35789d5377b41b9b057b50bc6d60fa76ca"],
  ["ax3302m01.mrom2", 0, 0x2000000, "4e0fd8273458a6dbafce1da3d7950ea44e705ec29bc965cd5b6b89b3561fc249", "1049e1704c4d2687fbdc8c793010980ae7fff4014bf4f6c9c951d1bb2d325444"],
  ["ax3303m01.mrom3", 0, 0x2000000, "b1f438cf99b3063e495e4c4a0bc1957d4d765efb839997ac2e52f2bdb1505888", "c9076b12485f03aeb5a94643be6afd6e1ac67f47959dc2a647e1d82a69251868"],
  ["ax3304m01.mrom4", 0, 0x2000000, "ebfb0a01933b98628cfe55c5f38815f9c2b4ede219fe279558035b5ec44aa53d", "d36a308f4b166bb65650a246453adf1086d09004b564ddb7c1eecc70a137898e"],
  ["ax3305m01.mrom5", 0, 0x2000000, "7a46a31d86eb6c0820c8c36687817db2e0af3ac2f89b0dcee94351df2748efbb", "2a8baf9e7b6c2b53b638b597f80862d7d5188be108ba9eeb3c7335e79805a633"],
  ["ax3306m01.mrom6", 0, 0x2000000, "48d0412acd86689cc0ed826ea5300f8703c60a59ef9a7ce2bf8f5774f47052d4", "470016a03df7db391c2aac6b2e9894b19a2e6edc803e74af21f5abe2b28a5484"],
  ["ax3307m01.mrom7", 0, 0x2000000, "e0dea01bf9a779aa6921179ca8360e29e76b471eb7acb7cb3b12cc941f9ecd4e", "440c5ad8c2600235e4b6abdd1e6bb82e595172a54e1ca7c9355a130e8f28938b"],
].map(([name, offset, size, sha256, decSha256]) => ({ name, offset, size, sha256, decSha256, game: "ngbc" }));

/** Fichas de los juegos (equivalen a dreamcast/games/registry.py y dreamcast/loader/game_*.h). `assets`: carpeta del loader y el IP.BIN;
 * `conversion` y `nvram`: archivos de esa carpeta en el sitio publicado; `coinLayout`: layout del menú con moneda (el inicial sin free play). */
export const GAMES = {
  kofxi: { id: "kofxi", title: "The King of Fighters XI", short: "KOF XI", key: KEY, roms: ROMS, fmem: FMEM, layouts: LAYOUT_NAMES, volume: "KOF XI",
    baseVolume: "KOFXI-BASE", firstReadLen: 1189920, cfgMagic: "KOFXICFG", assets: "assets/", conversion: "dc_conversion.json",
    nvram: "nvram_unlocked.bin", langs: true, coinLayout: -1, outDir: "KOF XI (Dreamcast)", zip: "kofxi-dreamcast-gdi.zip" },
  ngbc: { id: "ngbc", title: "NeoGeo Battle Coliseum", short: "NGBC", key: 0xa0, roms: NGBC_ROMS, fmem: "ax3301p01.fmem1",
    layouts: [...LAYOUT_NAMES, "JAPAN+COIN"], volume: "NGBC", baseVolume: "NGBC-BASE", firstReadLen: 1395200, cfgMagic: "NGBC_CFG",
    assets: "assets/ngbc/", conversion: "receita.json", nvram: "nvram.bin", langs: false, coinLayout: 8, outDir: "NGBC (Dreamcast)",
    zip: "ngbc-dreamcast-gdi.zip" },
};

export async function sha256(buf) {
  const d = await globalThis.crypto.subtle.digest("SHA-256", buf);
  return [...new Uint8Array(d)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

// ---- Descifrado (src/aw_crypto.py) ----
const PERM = [
  [14, 1, 11, 15, 7, 3, 8, 13, 0, 4, 2, 12, 6, 10, 5, 9],
  [8, 10, 1, 3, 7, 4, 11, 2, 5, 15, 6, 0, 12, 13, 9, 14],
  [4, 5, 9, 6, 1, 13, 7, 11, 10, 0, 14, 12, 8, 15, 2, 3],
  [12, 7, 11, 2, 0, 5, 15, 6, 1, 8, 14, 4, 9, 13, 3, 10],
];
const SBOXES = [
  [[11,8,6,25,2,7,23,28,5,10,21,20,1,26,17,19,14,27,22,30,15,4,9,24,31,3,16,12,0,18,29,13], [13,5,9,6,4,2,11,10,12,0,8,1,3,14,15,7], [1,13,11,3,8,7,9,10,12,15,4,14,0,5,6,2], [3,0,5,6,2,4,1,7]],
  [[9,15,28,7,13,24,2,23,21,1,22,16,18,8,17,31,27,6,30,12,4,20,5,19,0,25,3,29,10,14,11,26], [5,2,13,11,8,6,12,1,4,3,0,10,14,15,7,9], [11,6,10,0,12,1,8,14,2,9,13,3,7,4,15,5], [1,5,6,2,4,7,3,0]],
  [[17,25,29,27,5,11,10,21,2,8,13,0,30,3,14,16,22,1,7,15,31,18,4,20,9,19,26,24,23,28,12,6], [15,3,2,11,7,14,6,12,1,13,0,8,9,4,10,5], [6,12,5,7,4,8,2,3,1,14,13,11,9,10,0,15], [5,1,0,3,4,6,2,7]],
  [[7,21,9,20,10,28,31,11,16,15,14,30,27,23,5,25,0,22,24,2,6,17,3,18,4,12,13,19,26,1,29,8], [10,6,5,1,13,0,9,2,15,14,7,11,8,3,12,4], [8,6,15,13,2,7,1,3,11,0,14,10,4,5,12,9], [6,5,4,1,0,2,3,7]],
];
const XOR = [0x0000, 0x0000, 0x97cf, 0x4be3, 0x2255, 0x8dd6, 0x0000, 0xc6a2, 0xa1e8, 0xb3bf, 0x3b1a, 0x547a, 0x0000, 0x935f, 0x0000, 0x0000];
const ADDR_SWAP = [13, 5, 2, 14, 10, 9, 4, 15, 11, 6, 1, 12, 8, 7, 3, 0];
const bitswap16 = (v, vec) => { let r = 0; for (let i = 0; i < 16; i++) r |= ((v >> vec[i]) & 1) << (15 - i); return r; };

function tables(key) {
  const pbox = PERM[key >> 6], [S0, S1, S2, S3] = SBOXES[(key >> 4) & 3], xv = XOR[key & 15];
  const textVec = pbox.map((_, i) => pbox[15 - i]);
  const text = new Uint16Array(65536), addr = new Uint16Array(65536), sbox = new Uint16Array(65536);
  for (let v = 0; v < 65536; v++) {
    text[v] = bitswap16(v, textVec);
    addr[v] = bitswap16(v, ADDR_SWAP);
    sbox[v] = ((S3[v >> 13] << 13) | (S2[(v >> 9) & 15] << 9) | (S1[(v >> 5) & 15] << 5) | S0[v & 31]) ^ xv;   // las 4 S-box en una sola tabla
  }
  return { text, addr, sbox };
}
const T = {};

/** Descifra palabras de 16 bits little-endian; `byteOffset` = posición del archivo en el espacio de la placa. */
export function decrypt(enc, byteOffset, key = KEY) {
  const t = T[key] ??= tables(key);
  const n = enc.length >> 1, out = new Uint8Array(n * 2);
  const base = byteOffset >>> 1, { text, addr, sbox } = t;
  for (let i = 0, j = 0; i < n; i++, j += 2) {
    const p = sbox[text[enc[j] | (enc[j + 1] << 8)] ^ addr[(base + i) & 0xffff]];
    out[j] = p; out[j + 1] = p >> 8;
  }
  return out;
}

// ---- Conversión AW -> DC de megavolt (dreamcast/gdi-from-rom/dc_conversion.py) ----
const LOAD_BASE = 0x8c010000;
const hex = (s) => Uint8Array.from(s.match(/../g) ?? [], (h) => parseInt(h, 16));
const eq = (a, o, b) => { for (let i = 0; i < b.length; i++) if (a[o + i] !== b[i]) return false; return true; };
const GAME_HEAD = hex("02d20293322203a00900ff001c815fa0");     // primeros 16 B del track04; main.c los verifica
const asciiSlice = (d, o, n) => String.fromCharCode(...d.subarray(o, o + n));

/** True si `dec` parece el programa descifrado de KOF XI (cabecera Atomiswave), original o hackeado. */
export function isKofxiFmem(dec) {
  return dec.length === FMEM_SPEC.size &&
    asciiSlice(dec, 0, 16).startsWith("SYSTEM_X_APP") &&
    asciiSlice(dec, 16, 32).startsWith("SNK-PLAYMORE") &&
    asciiSlice(dec, 48, 32).startsWith("THE KING OF FIGHTERS XI");
}

export async function buildTrack04(fmemDec, table) {
  const original = (await sha256(fmemDec)) === table.fmem1_dec_sha256;
  if (!original && !isKofxiFmem(fmemDec)) throw new Error("fmem1 descifrada desconocida: no es el programa de KOF XI (cabecera distinta)");
  if (fmemDec.length < table.fmem_skip + table.payload) throw new Error("fmem1 demasiado corta");
  const img = new Uint8Array(table.track04_len);
  img.set(fmemDec.subarray(table.fmem_skip, table.fmem_skip + table.payload));
  const zones = table.zones.map((z) => ({ o: parseInt(z.addr, 16) - LOAD_BASE, aw: hex(z.aw), dc: hex(z.dc), addr: z.addr }));
  for (const z of zones) if (!eq(img, z.o, z.aw) && !eq(img, z.o, z.dc))
    throw new Error("zona " + z.addr + ": bytes AW inesperados (¿ROM hackeada incompatible con la conversión?)");
  for (const z of zones) img.set(z.dc, z.o);
  if (!original) {
    if (!eq(img, 0, GAME_HEAD)) throw new Error("el juego hackeado no conserva la cabecera de arranque que espera el loader");
    return img;
  }
  if ((await sha256(img)) !== table.track04_sha256) throw new Error("el track04 generado no coincide con el SHA-256 de referencia");
  return img;
}

/** Programa descifrado de NGBC -> track04. La receta solo trae los bytes nuevos: la ROM se comprobó por SHA-256 y aquí el resultado. */
export async function buildTrack04Ngbc(fmemDec, recipe) {
  const img = new Uint8Array(recipe.tamanho_track04);
  img.set(fmemDec.subarray(recipe.inicio, recipe.inicio + recipe.tamanho));
  for (const [off, bytes] of recipe.zonas) img.set(hex(bytes), off);
  if ((await sha256(img)) !== recipe.sha256_track04) throw new Error("NGBC: el track04 generado no coincide con el SHA-256 de la receta");
  return img;
}

// ---- Plantillas generadas (dreamcast/gdi-from-rom/gen_templates.py) ----
const SEC = 2048;
export const GDI = "4\n1 0 4 2048 track01.iso 0\n2 450 0 2352 track02.raw 0\n3 45000 4 2048 track03.iso 0\n4 450000 4 2048 track04.iso 0\n";
const ascii = (s) => Uint8Array.from(s, (c) => c.charCodeAt(0));
const ljust = (s, n) => ascii(s.padEnd(n, " "));
const WEB_CFG_OFF_CHOICE = 9, WEB_CFG_OFF_CUSTOM = 11, WEB_CFG_LEN = 24;

/** Bloque web_cfg del loader: {pos, fns}, con fns = nombres de función en la numeración de ese binario. */
function findWebCfg(loader, game) {
  const magic = ascii(GAMES[game].cfgMagic);
  let found = null;
  for (let i = 0; i <= loader.length - WEB_CFG_LEN; i++) {
    if (loader[i] !== magic[0] || !eq(loader, i, magic) || !WEB_CFG_FNS[loader[i + 8]]) continue;
    let sum = 0;
    for (let j = 0; j < WEB_CFG_LEN - 1; j++) sum += loader[i + j];
    if ((sum & 255) !== loader[i + WEB_CFG_LEN - 1]) continue;
    if (found) throw new Error("el loader tiene más de un bloque de configuración web");
    found = { pos: i, fns: WEB_CFG_FNS[loader[i + 8]] };
  }
  if (!found) throw new Error("el loader no tiene bloque de configuración web");
  return found;
}
/** Nombres de las funciones de botón que admite este loader. */
export const loaderFns = (loader, game = "kofxi") => findWebCfg(loader, game).fns;

/** Parchea en el loader el layout inicial de P1/P2 y CUSTOM 1/2 (bloque web_cfg de menu_draw.h). */
export function patchLoaderConfig(loader, cfg, game = "kofxi") {
  if (!cfg) return loader;
  const { choice, custom } = cfg;
  if (!Array.isArray(choice) || choice.length !== 2 || !Array.isArray(custom) || custom.length !== 2)
    throw new Error("configuración de layouts inválida");
  for (const c of choice)
    if (!Number.isInteger(c) || c < 0 || c >= GAMES[game].layouts.length + 2) throw new Error("layout elegido inválido");
  for (const slot of custom) {
    if (!Array.isArray(slot) || slot.length !== CUSTOM_BTNS.length) throw new Error("layout CUSTOM inválido");
    for (const v of slot)
      if (!Number.isInteger(v) || v < 0 || v > DEFAULT_FN) throw new Error("función de botón inválida");
  }
  const { pos, fns } = findWebCfg(loader, game);
  const code = (v) => {
    const c = fns.indexOf(FN_NAMES[v]);
    if (c < 0) throw new Error("este loader no admite la función " + FN_NAMES[v]);
    return c;
  };
  const out = new Uint8Array(loader);
  out[pos + WEB_CFG_OFF_CHOICE] = choice[0];
  out[pos + WEB_CFG_OFF_CHOICE + 1] = choice[1];
  for (let s = 0; s < 2; s++)
    for (let b = 0; b < CUSTOM_BTNS.length; b++)
      out[pos + WEB_CFG_OFF_CUSTOM + s * CUSTOM_BTNS.length + b] = code(custom[s][b]);
  let sum = 0;
  for (let i = 0; i < WEB_CFG_LEN - 1; i++) sum += out[pos + i];
  out[pos + WEB_CFG_LEN - 1] = sum & 255;
  return out;
}
function both16(v) { return [v & 255, v >> 8, v >> 8, v & 255]; }
function both32(v) { const le = [v & 255, (v >>> 8) & 255, (v >>> 16) & 255, v >>> 24]; return [...le, ...le.slice().reverse()]; }
function u32le(a, o, v) { new DataView(a.buffer, a.byteOffset).setUint32(o, v, true); }
function u32be(a, o, v) { new DataView(a.buffer, a.byteOffset).setUint32(o, v, false); }
function record(name, lba, length, isDir) {
  let n = 33 + name.length; n += n & 1;
  const r = new Uint8Array(n);
  r[0] = n; r.set(both32(lba), 2); r.set(both32(length), 10); r[25] = isDir ? 2 : 0;
  r.set(both16(1), 28); r[32] = name.length; r.set(name, 33);
  return r;
}
function iso(baseLba, sectors, files, volume) {
  const img = new Uint8Array(sectors * SEC), root = baseLba + 20;
  const p = img.subarray(16 * SEC, 17 * SEC);
  p.set(ascii("\x01CD001\x01"));
  p.set(ljust("SEGA SEGAKATANA", 32), 8); p.set(ljust(volume, 32), 40);
  p.set(both32(sectors), 80); p.set(both16(1), 120); p.set(both16(1), 124); p.set(both16(SEC), 128);
  p.set(both32(10), 132); u32le(p, 140, baseLba + 18); u32be(p, 148, baseLba + 19);
  p.set(record([0], root, SEC, true), 156); p.fill(0x20, 190, 813); p[881] = 1;
  img.set(ascii("\xffCD001\x01"), 17 * SEC);
  for (const [s, le] of [[18, true], [19, false]]) {      // tablas de rutas: struct.pack("<BBIHBB") y (">BBIHBB")
    const v = new DataView(img.buffer, s * SEC, 10);
    v.setUint8(0, 1); v.setUint32(2, root, le); v.setUint16(6, 1, le);
  }
  let o = 20 * SEC;
  for (const r of [record([0], root, SEC, true), record([1], root, SEC, true), ...files.map(([n, l, s]) => record(ascii(n), l, s, false))]) { img.set(r, o); o += r.length; }
  return img;
}

/** Reemplaza todas las apariciones (sin solaparse) de `from` por `to`, mismo largo. Python: bytes.replace. */
function replaceAll(buf, from, to) {
  let n = 0;
  for (let i = 0; i <= buf.length - from.length; i++) if (buf[i] === from[0] && eq(buf, i, from)) { buf.set(to, i); i += from.length - 1; n++; }
  return n;
}

// ---- NVRAM inicial (dreamcast/gdi-from-rom/nvram.py) ----
export const LANGS = { ja: 0, en: 1, es: 2 };
const CRC_T = new Int32Array(256).map((_, n) => { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; return c; });
function crc32(b) { let c = -1; for (let i = 0; i < b.length; i++) c = CRC_T[(c ^ b[i]) & 255] ^ (c >>> 8); return (c ^ -1) >>> 0; }
function recCrc(buf, s, size, off) { const r = buf.slice(s, s + size); r.fill(0, off, off + 4); return crc32(r); }
function patchRecord(buf, [starts, size, off], byte, value) {
  const v = new DataView(buf.buffer);
  for (const s of starts) {
    if (v.getUint32(s + off, true) !== recCrc(buf, s, size, off)) throw new Error("NVRAM base: registro en 0x" + s.toString(16) + " con CRC inválido");
    buf[s + byte] = value;
    v.setUint32(s + off, recCrc(buf, s, size, off), true);
  }
}
/** Cola de track03: save desbloqueado + free play + idioma, con los CRC32 de cada registro recalculados. */
export function buildNvram(base, lang = "en", freeplay = true) {
  if (!(lang in LANGS)) throw new Error("idioma desconocido: " + lang);
  const buf = new Uint8Array(8 * SEC); buf.set(base);
  patchRecord(buf, [[0x120, 0x148], 0x28, 0x14], 0, freeplay ? 1 : 0);     // SXA_CREDIT_CONF: GAME MODE
  patchRecord(buf, [[0x240, 0x260], 0x20, 0x08], 2, LANGS[lang]);           // SXA_SYSTEM_SETTING: LANGUAGE
  setGamePage(buf, 2, [0x2038, 0x2042], hex("03000000040001000200"));     // BUTTON SETTINGS 3,0,4,1,2 como en el port de megavolt
  return buf;
}
/** Página de ajustes del juego: dos copias y sus CRC32 en las cabeceras de respaldo (0x20 y 0x80) que la tienen activa (ver nvram.py). */
function setGamePage(buf, id, offs, data, magic = 0x01234567) {
  const v = new DataView(buf.buffer);
  for (const o of offs) buf.set(data, o);
  let done = 0;
  for (const h of [0x20, 0x80]) {
    if (v.getUint32(h, true) !== magic || v.getUint32(h + 0x44, true) !== crc32(buf.subarray(h, h + 0x44)))
      throw new Error("NVRAM base: cabecera de respaldo en 0x" + h.toString(16) + " inválida");
    if (!buf[h + 5 + id]) continue;
    offs.forEach((o, k) => v.setUint32(h + 0x0C + 8 * id + 4 * k, crc32(buf.subarray(o, o + data.length)), true));
    v.setUint32(h + 0x44, crc32(buf.subarray(h, h + 0x44)), true);
    done++;
  }
  if (!done) throw new Error("NVRAM base: ninguna cabecera tiene activa la página " + id);
}
/** NVRAM de NGBC (de ngbc-dreamcast, sin free play): cambian GAME MODE y BUTTON SETTINGS. */
export function buildNvramNgbc(base, freeplay = true) {
  const buf = new Uint8Array(base);
  patchRecord(buf, [[0x120, 0x148], 0x28, 0x14], 0, freeplay ? 1 : 0);
  setGamePage(buf, 2, [0x202e, 0x2038], hex("00000300010004000200"), 0x05077250);     // BUTTON SETTINGS 0,3,1,4,2 (ver nvram.py)
  return buf;
}
const NGBC_NVRAM_SHA = "0c80b846274ac6bd3d362eb3e9e266895aab72d5111649722fa56d5775d1c047";
export const NVRAM_BASE_SHA = "3bfe4ce0d5caf7397c12e4029ee342837214a1836f3891718f9737024dd897fb";

// ---- Disco final (assemble.py + make_gdi.py) ----
const LOADER_SECTORS = 256, PAD_SECTORS = 64, T3_BASE = 45000;

function set1stReadLen(t3, length) {
  const v = new DataView(t3.buffer, t3.byteOffset), pvd = 16 * SEC;
  const rootExt = v.getUint32(pvd + 158, true), rootLen = v.getUint32(pvd + 166, true), base = (rootExt - T3_BASE) * SEC;
  for (let i = 0; i < rootLen && t3[base + i];) {
    const n = t3[base + i], name = String.fromCharCode(...t3.subarray(base + i + 33, base + i + 33 + t3[base + i + 32]));
    if (name === "1ST_READ.BIN;1") {
      if (v.getUint32(base + i + 2, true) !== 450000) throw new Error("1ST_READ.BIN fuera del LBA 450000");
      v.setUint32(base + i + 10, length, true); v.setUint32(base + i + 14, length, false);
      return;
    }
    i += n;
  }
  throw new Error("no se encontró 1ST_READ.BIN en track03");
}

/**
 * Arma el GDI de `game` (kofxi o ngbc). `dec` = {nombre: Uint8Array descifrado y verificado}; `ipBin` (32 KiB, makeip de KOS), `loader` (1ST_READ.BIN), `table` (dc_conversion.json o receita.json),
 * `nvramBase` (nvram_unlocked.bin), `lang` (en/es/ja), `freeplay`, `layout` opcional = {choice:[P1,P2], custom:[2][6]}.
 * NGBC sin `layout` y sin free play empieza en JAPAN+COIN, como build_all.py. Devuelve [{name, parts: Uint8Array[], size}] en el orden del .gdi; track03 se entrega por partes para no copiar 224 MiB.
 */
export async function buildGdi({ dec, ipBin, loader, table, nvramBase, lang = "en", freeplay = true, volume, layout = null, game = "kofxi" }) {
  const g = GAMES[game], ngbc = game === "ngbc";
  if (!layout && !freeplay && g.coinLayout >= 0) layout = { choice: [g.coinLayout, g.coinLayout], custom: [0, 1].map(() => Array(CUSTOM_BTNS.length).fill(DEFAULT_FN)) };
  if ((await sha256(nvramBase)) !== (ngbc ? NGBC_NVRAM_SHA : NVRAM_BASE_SHA)) throw new Error(g.nvram + " distinto del esperado");
  if (ipBin.length !== 16 * SEC) throw new Error("IP.BIN de " + ipBin.length + " B");
  const ldr = patchLoaderConfig(loader, layout, game);
  if (ldr.length > LOADER_SECTORS * SEC) throw new Error("el loader no cabe en " + LOADER_SECTORS + " sectores");
  const prog = await (ngbc ? buildTrack04Ngbc : buildTrack04)(dec[g.fmem], table);
  const head = iso(45000, 300, [["1ST_READ.BIN;1", 450000, g.firstReadLen]], g.baseVolume); head.set(ipBin);
  const t1 = iso(0, 300, [], g.baseVolume);
  const donor = ascii(g.baseVolume), vol = ljust(volume ?? g.volume, donor.length).subarray(0, donor.length);
  replaceAll(head, donor, vol); replaceAll(t1, donor, vol);
  set1stReadLen(head, ldr.length);
  const tail = ngbc ? buildNvramNgbc(nvramBase, freeplay) : buildNvram(nvramBase, lang, freeplay);
  const t4 = new Uint8Array(LOADER_SECTORS * SEC + prog.length + PAD_SECTORS * SEC);
  t4.set(ldr); t4.set(prog, LOADER_SECTORS * SEC);
  const mroms = g.roms.filter((r) => r.name !== g.fmem).map((r) => dec[r.name]);
  const files = [
    { name: "disc.gdi", parts: [ascii(GDI)] },
    { name: "track01.iso", parts: [t1] },
    { name: "track02.raw", parts: [new Uint8Array(526 * 2352)] },
    { name: "track03.iso", parts: [head, ...mroms, tail] },
    { name: "track04.iso", parts: [t4] },
  ];
  for (const f of files) f.size = f.parts.reduce((s, p) => s + p.length, 0);
  return files;
}

/** Identifica una ROM cifrada por tamaño y SHA-256 (el nombre del archivo no importa). Devuelve su ficha o null. */
export async function identify(buf) {
  const c = Object.values(GAMES).flatMap((g) => g.roms).filter((r) => r.size === buf.length);
  if (!c.length) return null;
  const h = await sha256(buf);
  return c.find((r) => r.sha256 === h) ?? null;
}

/** Descifra una ROM ya identificada y comprueba el SHA-256 del resultado (o la cabecera si es una fmem1 hackeada). */
export async function decryptRom(spec, enc) {
  const d = decrypt(enc, spec.offset, GAMES[spec.game].key);
  if (spec.hacked) {
    if (!isKofxiFmem(d)) throw new Error(spec.name + ": no parece una ROM de KOF XI (cabecera desconocida)");
  } else if ((await sha256(d)) !== spec.decSha256) {
    throw new Error(spec.name + ": el resultado descifrado no coincide con el SHA-256 esperado");
  }
  return d;
}
