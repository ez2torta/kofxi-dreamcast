# Plan: armar el GDI de Dreamcast desde las ROM de Atomiswave, sin el GDI original

**Fecha:** 2026-11-23. **Estado:** G0 a G5 implementados y verificados en el PC (`dreamcast/gdi-from-rom/`); **falta G6 (prueba en consola)**.
**Rector:** plan maestro. Frente lateral Dreamcast; no abre otro ni cambia prioridades. Continúa el
[plan del menú de botones](plan-button-config-dreamcast.md) y el de Mad Gear y gatillos.

## Objetivo

Que, dadas las ROM de Atomiswave de KOF XI (`ax3201p01.fmem1` y `ax3201m01..ax3207m01.mrom1..7`), un solo comando produzca el GDI completo
(loader con menú, Mad Gear opcional, capa de botones) **sin leer el GDI original** que hoy exige `make_gdi.py --src`. Ese GDI es una mezcla de
trabajos previos del usuario y no es reproducible.

## Qué es el GDI de hoy (medido el 2026-11-23 contra el GDI de referencia)

| Pieza | Tamaño | Qué es | Evidencia |
|---|---:|---|---|
| `track04.iso` | 1 191 936 B | `fmem1` descifrado (desde `0x100`) **con una conversión a Dreamcast**, más relleno | `track04[off] = fmem1.dec[off+0x100]` salvo la conversión |
| conversión a DC | **29 zonas, 1183 B, 328 palabras** | entrada Maple, acceso al GD, literales; la mayor es `0x8C03E410..0x8C03E678` (616 B) y `0x8C03F218..0x8C03F37C` (356 B) | diff del `track04` original (SHA `93c36dae`) contra `fmem1.dec` (SHA `6374d8cf…`) |
| `track03.iso` | 235 511 808 B | cabecera de 300 sectores (`0x96000` B) + **`mrom1..7.dec` concatenadas, exactas** desde `0x96000` + cola de 8 sectores | comparadas las 7 ROM descifradas con el disco: idénticas byte a byte |
| cabecera de `track03` | 614 400 B | sectores no vacíos: 0 a 7, 11 a 12 y 16 a 85 (IP.BIN y un ISO9660 con `0GDTEX.PVR`, `1ST_READ.BIN`, `COPYRIGH.TXT`) | el volumen ISO se llama **METAL SLUG 6**: el disco base es de otro juego con el IP.BIN renombrado a «King of Fighters XI» |
| `track01.iso` | 614 400 B (300 sectores) | 9 sectores distintos (IP.BIN repetido y relleno) | análisis de sectores |
| `track02.raw` | 1 237 152 B (526 sectores de 2352) | 281 sectores distintos | análisis de sectores |
| `1ST_READ.BIN` | LBA 450 000 | en el disco original es el `track04`; en el nuestro es el loader (256 sectores) + juego + 64 de relleno | `make_gdi.py` |

Consecuencia: las **mask-ROM ya están completas y descifradas en `track03`** (se obtienen de las ROM con `src/aw_crypto.py`, ya probado en el repo), y el programa sale de
`fmem1`. Lo que **no sale de las ROM**: IP.BIN (arranque de Sega), el ISO9660, `track01` y `track02`, y los 1183 B de conversión.

## Fases

| # | Fase | Aceptación |
|---|---|---|
| G0 ✔ | `handoff.S` pasa a `third_party/naomi-dc-port-kit/` con licencia MIT, origen y SHA-256 (`NOTICE.md`) | el loader compilado es **idéntico** (SHA-256 `cbedcf01…` antes y después) |
| G1 ✔ | **Tabla de conversión.** Extraer una vez las 29 zonas a `dreamcast/gdi-from-rom/dc_conversion.json` (dirección, bytes AW esperados, bytes DC, SHA de `fmem1.dec`) y un `apply` que comprueba cada byte antes de escribir | `apply(fmem1.dec)` = `track04` original (SHA `93c36dae…`); rechaza otra versión de ROM sin escribir |
| G2 ✔ | **Datos de `track03` desde las ROM**: descifrar `mrom1..7` y `fmem1` (usar `src/aw_crypto.py`; claves en `decrypted/.romset.stamp` / `unpack.py`) y concatenar | SHA-256 de cada `.dec` igual a los actuales; ensamblado igual a `track03[0x96000:+224 MiB]` |
| G3 ✔ | **Cabecera de `track03`**: generar IP.BIN y el ISO9660 (PVD, tablas de rutas, raíz con `0GDTEX.PVR`, `1ST_READ.BIN`, `COPYRIGH.TXT`) con extents fijos | los 300 sectores iguales al disco de referencia **salvo** campos de identidad declarados (título, volumen); `isoinfo`/`7z` listan los 3 archivos |
| G4 ✔ | **`track01`, `track02` y `disc.gdi`** como plantillas versionadas con SHA-256 y procedencia (o generadas, si el análisis de sectores lo permite) | byte a byte iguales a la referencia; `disc.gdi` generado |
| G5 ✔ | **`build_all`**: `roms/` -> GDI final (loader, capa, Mad Gear opcional), con todas las pruebas | GDI byte a byte igual al actual (salvo identidad), sin ninguna ruta al GDI original |
| G6 | **Prueba del usuario** en GDEMU y Flycast con el GDI generado | arranca, menú, juego, cheats y gatillos como hoy |

Mientras exista, el GDI de referencia sirve de **oráculo** de G1 a G5 (comparación byte a byte) y puede borrarse después: basta guardar los SHA-256.

## Resultado (2026-11-23)

Decisiones del usuario: la conversión es de **megavolt (dreamcast-talk.com)**; plantillas extraídas del GDI actual (opción a); volumen renombrado a «KOF XI».
Informe: [dreamcast-gdi-desde-rom-atomiswave-2026-11-23.md](../research/runtime/dreamcast-gdi-desde-rom-atomiswave-2026-11-23.md). Comandos: `make dc-gdi`, `make dc-test`. README y pruebas en [`dreamcast/gdi-from-rom/`](../../dreamcast/gdi-from-rom/README.md).
- **G1:** 28 zonas / 1272 B (zonas unidas a ≤ 8 B) en `dc_conversion.json`; `apply` reproduce el `track04` con SHA-256 `93c36dae…`; otra revisión de ROM o un byte esperado distinto se rechaza sin escribir.
- **G2:** `roms.py` descifra las 8 ROM (57 s) con verificación de SHA-256 cifrado y descifrado (de `src/kofxi_tool.py`) y caché.
- **G3/G4 (decisión: plantilla, no generador):** cabecera de `track03` (IP.BIN + ISO9660), cola, `track01`, `track02` y `.gdi` como plantillas comprimidas (~360 KB). No se escribió un generador de ISO9660: la plantilla es idéntica por construcción y `make_gdi.py` ya ajusta el largo de `1ST_READ.BIN`.
- **G5:** `build_all.py` ROM -> GDI. Con `--keep-donor-volume` la base es **idéntica byte a byte** a la de referencia; con «KOF XI» el disco final es idéntico al `gdi-triggers` ya probado salvo 22 bytes del volumen.
- **Pendiente G6:** probar `build/gdi-kofxi` en GDEMU (y, si falla, `--keep-donor-volume`). Opcional después: construir IP.BIN con el Katana SDK y borrar la dependencia de las plantillas.

## Decisiones (resueltas; texto original)

1. **IP.BIN y plantillas de `track01`/`track02`:** (a) extraerlos una vez del GDI actual y versionarlos como plantilla (rápido, byte a byte idéntico, pero contiene código
   de arranque de Sega); (b) construirlos con el IP del **Katana SDK** que está en el repo (`SEGA Katana Dreamcast SDK R2.00J.ISO`), que es más limpio pero está sin explorar
   y puede no dar idéntico. Recomiendo (a) para tener el oráculo y probar (b) después.
2. **Procedencia de los 1183 B de conversión.** No sé quién los escribió. Si no son tuyos, hay que atribuirlos antes de publicar (en `NOTICE.md`).
3. **Identidad del disco:** hoy el volumen ISO dice METAL SLUG 6 y el IP.BIN dice King of Fighters XI. ¿Quieres que el volumen diga KOF XI?
4. **Alcance:** solo KOF XI. Otro juego exige repetir el análisis (conversión, ganchos, cheats); no está en este plan.

## Riesgos y límites

- **Hardware:** un disco generado no se puede probar aquí; la única validación es byte a byte contra el actual y la prueba del usuario (G6).
- El ISO9660 y el IP.BIN son los puntos con más riesgo de arranque en consola real (el BIOS inspecciona esos bytes). Por eso G3 exige igualdad con la referencia y no solo «que liste bien».
- Que las ROM descifradas coincidan con el disco no prueba que las ROM de **otra revisión** den lo mismo; las comprobaciones de SHA-256 lo detectan.
- Ninguna fase cierra un paquete P ni C del plan maestro ni demuestra equivalencia.
- El kit de senkosp ([make_gdi.py](https://github.com/CaptainKoffski/senkosp2dreamcast)) usa la misma idea («disco donante» verbatim y solo cambia `track04`), pero con otro tipo de conversión (shims); sirve de referencia, no de dependencia.
