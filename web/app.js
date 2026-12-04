import { ROMS } from "./core.js";
import { makeZip } from "./zip.js";

const REPO = "https://github.com/ez2torta/kofxi-dreamcast";
const T = {
  en: {
    intro: "Builds a Dreamcast GDI of <b>The King of Fighters XI</b> from <b>your own Atomiswave ROMs</b>, with a loader to pick button layouts and cheats before the game starts.",
    private: "Everything runs in your browser: your ROMs are never uploaded anywhere.",
    credit: "The first Dreamcast port of KOF XI is <b>megavolt</b>'s work. The Atomiswave → Dreamcast conversion used here is his, included unmodified and credited. This tool rebuilds that port from the ROMs and adds a loader. <a href=\"" + REPO + "/blob/main/NOTICE.md\">Credits</a>",
    step1: "1 · Your ROMs",
    drop: "Drop the ROM files or the set's .zip here, or click to choose",
    dropHint: "ax3201p01.fmem1 and ax3201m01.mrom1 … ax3207m01.mrom7 (checked by SHA-256, names don't matter)",
    step2: "2 · Build",
    gameLang: "Game language", freeplay: "Free play (no coins needed)",
    unlockNote: "All characters, sub-bosses and bosses come unlocked. The Dreamcast port doesn't save these settings, so they apply on every boot.",
    build: "Build GDI",
    doneText: "Done. Save the disc (≈ 239 MB, 5 files):",
    saveDir: "Save to a folder",
    saveZip: "Download .zip",
    howto: "Copy the folder to your GDEMU/ODE SD card or open disc.gdi in an emulator. In the loader menu: left/right picks the player, up/down the layout, START begins.",
    footer: "Unofficial fan project, MIT licensed. No ROMs, BIOS or game data are distributed. The King of Fighters XI is © SNK. <a href=\"" + REPO + "\">Source code</a>",
    missing: "missing", decrypting: "decrypting…", ok: "verified",
    checking: "checking %s", notMatch: "%s: not part of the expected set (size/SHA-256)", assembling: "assembling the disc…",
    checksum: "computing checksums…", ready: "%d of %d ROMs ready", built: "disc built in %s s", saved: "saved in the folder %s",
    zipReady: "zip ready", error: "error: %s", noDir: "This browser can't write folders; use the .zip download.",
  },
  es: {
    intro: "Arma un GDI de Dreamcast de <b>The King of Fighters XI</b> desde <b>tus propias ROM de Atomiswave</b>, con un loader para elegir layouts de botones y cheats antes de empezar.",
    private: "Todo corre en tu navegador: tus ROM no se suben a ninguna parte.",
    credit: "El primer port de KOF XI a Dreamcast es obra de <b>megavolt</b>. La conversión de Atomiswave a Dreamcast que se usa aquí es suya, incluida sin cambios y con crédito. Esta herramienta rearma ese port desde las ROM y le agrega un loader. <a href=\"" + REPO + "/blob/main/NOTICE.md\">Créditos</a>",
    step1: "1 · Tus ROM",
    drop: "Suelta aquí las ROM o el .zip del set, o haz clic para elegirlos",
    dropHint: "ax3201p01.fmem1 y ax3201m01.mrom1 … ax3207m01.mrom7 (se comprueban por SHA-256; el nombre no importa)",
    step2: "2 · Armar",
    gameLang: "Idioma del juego", freeplay: "Free play (sin monedas)",
    unlockNote: "Todos los personajes, subjefes y jefes vienen desbloqueados. El port de Dreamcast no guarda estos ajustes, así que valen en cada arranque.",
    build: "Armar GDI",
    doneText: "Listo. Guarda el disco (≈ 239 MB, 5 archivos):",
    saveDir: "Guardar en una carpeta",
    saveZip: "Descargar .zip",
    howto: "Copia la carpeta a la SD del GDEMU/ODE o abre disc.gdi en un emulador. En el menú del loader: izquierda/derecha elige jugador, arriba/abajo el layout, START empieza.",
    footer: "Proyecto no oficial, licencia MIT. No se distribuyen ROM, BIOS ni datos del juego. The King of Fighters XI es © SNK. <a href=\"" + REPO + "\">Código fuente</a>",
    missing: "falta", decrypting: "descifrando…", ok: "verificada",
    checking: "revisando %s", notMatch: "%s: no es del set esperado (tamaño/SHA-256)", assembling: "armando el disco…",
    checksum: "calculando sumas…", ready: "%d de %d ROM listas", built: "disco armado en %s s", saved: "guardado en la carpeta %s",
    zipReady: "zip listo", error: "error: %s", noDir: "Este navegador no puede escribir carpetas; usa la descarga .zip.",
  },
};
let lang = localStorage.getItem("lang") || (navigator.language.startsWith("es") ? "es" : "en");
const $ = (id) => document.getElementById(id);
const tr = (k, ...a) => { let s = T[lang][k] ?? k; for (const x of a) s = s.replace(/%[sd]/, x); return s; };
const state = Object.fromEntries(ROMS.map((r) => [r.name, "missing"]));
const OUT_DIR = "KOF XI (Dreamcast)";
let files = null, t0 = 0, busy = false;

function render() {
  document.documentElement.lang = lang;
  document.querySelectorAll("[data-i18n]").forEach((el) => (el.innerHTML = tr(el.dataset.i18n)));
  document.querySelectorAll("[data-lang]").forEach((b) => b.classList.toggle("on", b.dataset.lang === lang));
  $("roms").innerHTML = ROMS.map((r) => `<li class="${state[r.name]}"><code>${r.name}</code><span>${tr(state[r.name])}</span></li>`).join("");
  $("build").disabled = busy || files !== null || !ROMS.every((r) => state[r.name] === "ok");
}
const log = (k, ...a) => { $("log").textContent += tr(k, ...a) + "\n"; $("log").scrollTop = 1e9; };

const worker = new Worker(new URL("worker.js", import.meta.url), { type: "module" });
worker.onmessage = ({ data: m }) => {
  if (m.type === "log") log(m.key, m.arg);
  else if (m.type === "rom") { state[m.name] = m.state; render(); }
  else if (m.type === "ready") { busy = false; log("ready", m.have, m.total); render(); }
  else if (m.type === "error") { busy = false; log("error", m.message); render(); }
  else if (m.type === "done") {
    busy = false; files = m.files;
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

$("build").onclick = () => { busy = true; t0 = performance.now(); render(); worker.postMessage({ type: "build", volume: "KOF XI", lang: $("gameLang").value, freeplay: $("freeplay").checked }); };

$("saveDir").onclick = async () => {
  try {
    const root = await window.showDirectoryPicker({ mode: "readwrite" });
    const dir = await root.getDirectoryHandle(OUT_DIR, { create: true });
    for (const f of files) {
      const w = await (await dir.getFileHandle(f.name, { create: true })).createWritable();
      for (const p of f.parts) await w.write(p);
      await w.close();
    }
    log("saved", root.name + "/" + OUT_DIR);
  } catch (e) { if (e.name !== "AbortError") log("error", e.message); }
};
$("saveZip").onclick = () => {
  const url = URL.createObjectURL(makeZip(files, OUT_DIR));
  const a = Object.assign(document.createElement("a"), { href: url, download: "kofxi-dreamcast-gdi.zip" });
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 60000);
  log("zipReady");
};

$("gameLang").value = lang === "es" ? "es" : "en";
document.querySelectorAll("[data-lang]").forEach((b) => (b.onclick = () => { lang = b.dataset.lang; localStorage.setItem("lang", lang); render(); }));
render();
