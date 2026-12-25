import { GAMES, CUSTOM_BTNS, FN_NAMES, DEFAULT_FN, COIN_FN, loaderFns } from "./core.js";
import { makeZip } from "./zip.js";

const REPO = "https://github.com/ez2torta/kofxi-dreamcast";
const T = {
  en: {
    intro: "Builds a Dreamcast GDI of <b>The King of Fighters XI</b> or <b>NeoGeo Battle Coliseum</b> from <b>your own Atomiswave ROMs</b>, with a loader to pick button layouts (and KOF XI cheats) before the game starts.",
    private: "Everything runs in your browser: your ROMs are never uploaded anywhere.",
    credit: "The first Dreamcast port of KOF XI is <b>megavolt</b>'s work. The Atomiswave → Dreamcast conversion used here is his, included unmodified and credited. This tool rebuilds that port from the ROMs and adds a loader. <a href=\"" + REPO + "/blob/main/NOTICE.md\">Credits</a>",
    credit_ngbc: "The Dreamcast version of NGBC comes from the <b>ngbc-dreamcast</b> project, which adapted this loader and added the coin button, the reset combo and the VMU logo. Its GD-ROM code is attributed to <b>megavolt</b> (unconfirmed). <a href=\"" + REPO + "/blob/main/NOTICE.md\">Credits</a>",
    step1: "1 · Your ROMs",
    drop: "Drop the ROM files or the set's .zip here, or click to choose",
    dropHint: "ax3201p01.fmem1 and ax3201m01.mrom1 … ax3207m01.mrom7 (checked by SHA-256, names don't matter). A hacked fmem1 (e.g. Mad Gear) is also accepted.",
    dropHint_ngbc: "ngbc.zip, or ax3301p01.fmem1 (ax3301en_p01.fmem1 in some sets) and ax3301m01.mrom1 … ax3307m01.mrom7. Checked by SHA-256; names don't matter.",
    step2: "2 · Build",
    gameLang: "Game language", freeplay: "Free play (no coins needed)",
    unlockNote: "All characters, sub-bosses and bosses come unlocked. The Dreamcast port doesn't save these settings, so they apply on every boot.",
    unlockNote_ngbc: "The Dreamcast version doesn't save settings, so these apply on every boot.",
    noCoinNote: "Without free play you need a COIN button: pick a layout that has one (JAPAN+COIN in NGBC, or a CUSTOM) for each player.",
    layoutTitle: "Custom layouts (optional)",
    layoutHint: "Choose the initial layout for P1/P2 and define CUSTOM 1/2 if you want. STOCK leaves a button as in the original port. A layout saved in the VMU still loads over these defaults.",
    layoutP1: "Player 1", layoutP2: "Player 2", customN: "CUSTOM %d",
    coinNote: "COIN inserts a credit, but the game ignores coins while free play is on: untick “Free play” above to use it.",
    build: "Build GDI",
    doneText: "Done. Save the disc (≈ 239 MB, 5 files):",
    saveDir: "Save to a folder",
    saveZip: "Download .zip",
    howto: "Copy the folder to your GDEMU/ODE SD card or open disc.gdi in an emulator. In the loader menu: left/right picks the player, up/down the layout, START begins.",
    footer: "Unofficial fan project, MIT licensed. No ROMs, BIOS or game data are distributed. The King of Fighters XI and NeoGeo Battle Coliseum are © SNK. <a href=\"" + REPO + "\">Source code</a>",
    missing: "missing", decrypting: "decrypting…", ok: "verified", hacked: "verified (hacked)",
    checking: "checking %s", notMatch: "%s: not part of the expected set (size/SHA-256)", assembling: "assembling the disc…",
    checksum: "computing checksums…", ready: "%d of %d ROMs ready", built: "disc built in %s s", saved: "saved in the folder %s",
    zipReady: "zip ready", error: "error: %s", noDir: "This browser can't write folders; use the .zip download.",
  },
  es: {
    intro: "Arma un GDI de Dreamcast de <b>The King of Fighters XI</b> o <b>NeoGeo Battle Coliseum</b> desde <b>tus propias ROM de Atomiswave</b>, con un loader para elegir layouts de botones (y cheats en KOF XI) antes de empezar.",
    private: "Todo corre en tu navegador: tus ROM no se suben a ninguna parte.",
    credit: "El primer port de KOF XI a Dreamcast es obra de <b>megavolt</b>. La conversión de Atomiswave a Dreamcast que se usa aquí es suya, incluida sin cambios y con crédito. Esta herramienta rearma ese port desde las ROM y le agrega un loader. <a href=\"" + REPO + "/blob/main/NOTICE.md\">Créditos</a>",
    credit_ngbc: "La versión de Dreamcast de NGBC viene del proyecto <b>ngbc-dreamcast</b>, que adaptó este loader y agregó el botón de moneda, el reset y el logo de la VMU. Su código de GD-ROM se atribuye a <b>megavolt</b> (sin confirmar). <a href=\"" + REPO + "/blob/main/NOTICE.md\">Créditos</a>",
    step1: "1 · Tus ROM",
    drop: "Suelta aquí las ROM o el .zip del set, o haz clic para elegirlos",
    dropHint: "ax3201p01.fmem1 y ax3201m01.mrom1 … ax3207m01.mrom7 (se comprueban por SHA-256; el nombre no importa). También se acepta una fmem1 hackeada (p. ej. Mad Gear).",
    dropHint_ngbc: "ngbc.zip, o ax3301p01.fmem1 (ax3301en_p01.fmem1 en algunos sets) y ax3301m01.mrom1 … ax3307m01.mrom7. Se comprueban por SHA-256; el nombre no importa.",
    step2: "2 · Armar",
    gameLang: "Idioma del juego", freeplay: "Free play (sin monedas)",
    unlockNote: "Todos los personajes, subjefes y jefes vienen desbloqueados. El port de Dreamcast no guarda estos ajustes, así que valen en cada arranque.",
    unlockNote_ngbc: "La versión de Dreamcast no guarda ajustes, así que estos valen en cada arranque.",
    noCoinNote: "Sin free play hace falta un botón COIN: elige para cada jugador un layout que lo tenga (JAPAN+COIN en NGBC, o un CUSTOM).",
    layoutTitle: "Layouts personalizados (opcional)",
    layoutHint: "Elige el layout inicial de P1/P2 y define CUSTOM 1/2 si quieres. STOCK deja el botón como en el port original. Un layout guardado en la VMU se sigue cargando por encima de estos valores.",
    layoutP1: "Jugador 1", layoutP2: "Jugador 2", customN: "CUSTOM %d",
    coinNote: "COIN inserta un crédito, pero con free play el juego ignora las monedas: desmarca «Free play» arriba para usarlo.",
    build: "Armar GDI",
    doneText: "Listo. Guarda el disco (≈ 239 MB, 5 archivos):",
    saveDir: "Guardar en una carpeta",
    saveZip: "Descargar .zip",
    howto: "Copia la carpeta a la SD del GDEMU/ODE o abre disc.gdi en un emulador. En el menú del loader: izquierda/derecha elige jugador, arriba/abajo el layout, START empieza.",
    footer: "Proyecto no oficial, licencia MIT. No se distribuyen ROM, BIOS ni datos del juego. The King of Fighters XI y NeoGeo Battle Coliseum son © SNK. <a href=\"" + REPO + "\">Código fuente</a>",
    missing: "falta", decrypting: "descifrando…", ok: "verificada", hacked: "verificada (hackeada)",
    checking: "revisando %s", notMatch: "%s: no es del set esperado (tamaño/SHA-256)", assembling: "armando el disco…",
    checksum: "calculando sumas…", ready: "%d de %d ROM listas", built: "disco armado en %s s", saved: "guardado en la carpeta %s",
    zipReady: "zip listo", error: "error: %s", noDir: "Este navegador no puede escribir carpetas; usa la descarga .zip.",
  },
};
let lang = localStorage.getItem("lang") || (navigator.language.startsWith("es") ? "es" : "en");
const $ = (id) => document.getElementById(id);
const tr = (k, ...a) => { let s = T[lang][k] ?? k; for (const x of a) s = s.replace(/%[sd]/, x); return s; };
let game = "kofxi";                     // el elegido; cambia solo al soltar las ROM del otro
const G = () => GAMES[game];
const state = Object.fromEntries(Object.values(GAMES).map((g) => [g.id, Object.fromEntries(g.roms.map((r) => [r.name, "missing"]))]));
const trg = (k) => tr(T[lang][k + "_" + game] ? k + "_" + game : k);     // texto propio del juego, si lo hay
const UI_BTN_ORDER = ["X", "Y", "Z", "A", "B", "C"];
const layoutState = { custom: [Array(CUSTOM_BTNS.length).fill(DEFAULT_FN), Array(CUSTOM_BTNS.length).fill(DEFAULT_FN)] };
const fnsOf = Object.fromEntries(Object.keys(GAMES).map((g) => [g, FN_NAMES]));
let fnNames = FN_NAMES;                 // las que admite el loader publicado (ver loaderFns)
let files = null, filesGame = "kofxi", t0 = 0, busy = false;

function initLayouts() {
  const names = [...G().layouts, "CUSTOM 1", "CUSTOM 2"];
  for (const id of ["layoutP1", "layoutP2"])
    $(id).innerHTML = names.map((n, i) => `<option value="${i}">${n}</option>`).join("");
  const box = $("customEditors");
  box.innerHTML = "";
  for (let s = 0; s < 2; s++) {
    const slot = document.createElement("div");
    slot.className = "custom-slot";
    const title = document.createElement("strong");
    title.textContent = tr("customN", s + 1);
    const grid = document.createElement("div");
    grid.className = "custom-grid";
    for (const btn of UI_BTN_ORDER) {
      const idx = CUSTOM_BTNS.indexOf(btn);
      const cell = document.createElement("label");
      const span = document.createElement("span");
      span.textContent = btn;
      const sel = document.createElement("select");
      sel.innerHTML = fnNames.map((n) => [n, FN_NAMES.indexOf(n)]).map(([n, i]) => `<option value="${i}"${i === layoutState.custom[s][idx] ? " selected" : ""}>${n}</option>`).join("");
      sel.onchange = () => { layoutState.custom[s][idx] = Number(sel.value); coinNote(); };
      cell.append(span, sel);
      grid.append(cell);
    }
    slot.append(title, grid);
    box.append(slot);
  }
}

/** Avisa si un jugador usa COIN con free play, o si no hay free play y a alguno le falta COIN. */
function coinNote() {
  const n = G().layouts.length, fp = $("freeplay").checked;
  const coin = ["layoutP1", "layoutP2"].map((id) => Number($(id).value)).map((c) => c >= n ? layoutState.custom[c - n].includes(COIN_FN) : c === G().coinLayout);
  $("coinNote").hidden = !(fp && coin.includes(true));
  $("noCoinNote").hidden = fp || !coin.includes(false);
}

/** Cambia de juego: layouts del menú y textos propios. Los CUSTOM se conservan. */
function setGame(id) {
  if (id === game) return;
  if (files) {                          // el disco ya armado se descarta (el worker soltó sus ROM): para rehacerlo hay que volver a darlas
    for (const n of Object.keys(state[filesGame])) state[filesGame][n] = "missing";
    files = null; $("out").hidden = true;
  }
  game = id; fnNames = fnsOf[id];
  initLayouts(); defaultLayouts(); render();
}
/** Sin free play, NGBC empieza en JAPAN+COIN; con free play, en JAPAN. Solo toca lo que sigue en uno de esos dos. */
function defaultLayouts() {
  const c = G().coinLayout;
  if (c >= 0) for (const id of ["layoutP1", "layoutP2"]) if (["0", String(c)].includes($(id).value)) $(id).value = $("freeplay").checked ? "0" : String(c);
  coinNote();
}

function render() {
  document.documentElement.lang = lang;
  document.querySelectorAll("[data-i18n]").forEach((el) => (el.innerHTML = trg(el.dataset.i18n)));
  document.querySelectorAll("[data-lang]").forEach((b) => b.classList.toggle("on", b.dataset.lang === lang));
  document.querySelectorAll("[data-game]").forEach((b) => { b.classList.toggle("on", b.dataset.game === game); b.disabled = busy; });
  $("gameName").textContent = G().short;
  $("langRow").hidden = !G().langs;
  const st = state[game];
  $("roms").innerHTML = G().roms.map((r) => `<li class="${st[r.name]}"><code>${r.name}</code><span>${tr(st[r.name])}</span></li>`).join("");
  $("build").disabled = busy || files !== null || !G().roms.every((r) => st[r.name] === "ok" || st[r.name] === "hacked");
}
const log = (k, ...a) => { $("log").textContent += tr(k, ...a) + "\n"; $("log").scrollTop = 1e9; };

const worker = new Worker(new URL("worker.js", import.meta.url), { type: "module" });
worker.onmessage = ({ data: m }) => {
  if (m.type === "log") log(m.key, m.arg);
  else if (m.type === "rom") {
    if (m.game !== game && (files || Object.values(state[game]).every((x) => x === "missing"))) setGame(m.game);
    state[m.game][m.name] = m.state; render();
  }
  else if (m.type === "ready") { busy = false; log("ready", m.have[game], G().roms.length); render(); }
  else if (m.type === "error") { busy = false; log("error", m.message); render(); }
  else if (m.type === "done") {
    busy = false; files = m.files; filesGame = m.game;
    log("built", ((performance.now() - t0) / 1000).toFixed(1));
    $("out").hidden = false; if (!window.showDirectoryPicker) $("saveDir").hidden = true;
    render();
  }
};

function add(list) { if (!list.length) return; busy = true; render(); worker.postMessage({ type: "add", files: [...list] }); }
$("files").onchange = (e) => add(e.target.files);
const drop = $("drop");
drop.ondragover = (e) => { e.preventDefault(); drop.classList.add("over"); };
drop.ondragleave = () => drop.classList.remove("over");
drop.ondrop = (e) => { e.preventDefault(); drop.classList.remove("over"); add(e.dataTransfer.files); };
drop.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); $("files").click(); } };

$("build").onclick = () => {
  busy = true; t0 = performance.now(); render();
  worker.postMessage({
    type: "build", game, lang: $("gameLang").value, freeplay: $("freeplay").checked,
    layout: {
      choice: [Number($("layoutP1").value), Number($("layoutP2").value)],
      custom: layoutState.custom.map((s) => s.slice()),
    },
  });
};

$("saveDir").onclick = async () => {
  try {
    const root = await window.showDirectoryPicker({ mode: "readwrite" });
    const dir = await root.getDirectoryHandle(GAMES[filesGame].outDir, { create: true });
    for (const f of files) {
      const w = await (await dir.getFileHandle(f.name, { create: true })).createWritable();
      for (const p of f.parts) await w.write(p);
      await w.close();
    }
    log("saved", root.name + "/" + GAMES[filesGame].outDir);
  } catch (e) { if (e.name !== "AbortError") log("error", e.message); }
};
$("saveZip").onclick = () => {
  const url = URL.createObjectURL(makeZip(files, GAMES[filesGame].outDir));
  const a = Object.assign(document.createElement("a"), { href: url, download: GAMES[filesGame].zip });
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 60000);
  log("zipReady");
};

$("gameLang").value = lang === "es" ? "es" : "en";
document.querySelectorAll("[data-lang]").forEach((b) => (b.onclick = () => { lang = b.dataset.lang; localStorage.setItem("lang", lang); render(); }));
for (const id of ["layoutP1", "layoutP2"]) $(id).addEventListener("change", coinNote);
$("freeplay").addEventListener("change", defaultLayouts);
document.querySelectorAll("[data-game]").forEach((b) => (b.onclick = () => setGame(b.dataset.game)));
initLayouts();
render();
for (const g of Object.values(GAMES))
  fetch(new URL(g.assets + "1ST_READ.BIN", import.meta.url)).then((r) => { if (!r.ok) throw new Error(g.assets + "1ST_READ.BIN: HTTP " + r.status); return r.arrayBuffer(); })
    .then((b) => {
      fnsOf[g.id] = loaderFns(new Uint8Array(b), g.id);
      if (g.id !== game) return;
      fnNames = fnsOf[game];
      const p = ["layoutP1", "layoutP2"].map((id) => $(id).value);
      initLayouts(); $("layoutP1").value = p[0]; $("layoutP2").value = p[1]; coinNote();
    })
    .catch((e) => log("error", e.message));
