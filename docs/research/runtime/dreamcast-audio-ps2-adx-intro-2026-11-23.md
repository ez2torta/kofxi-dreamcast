> **Reemplazado (24-nov):** el toggle de una sola pista de este informe lo sustituye [el de 31 pistas](dreamcast-musica-ps2-zona-virtual-2026-11-24.md); `--toggle-adx` ya no existe. Aquí queda la historia de la primera prueba.

# Dreamcast: música ADX de PS2 en el port (prueba con la intro)

**Fecha:** 2026-11-23. **Estado:** experimental. En Flycast, un GDI con la intro de PS2 **no se cae**; no se confirmó de oído la calidad ni la velocidad. Sin probar en consola.

## Hallazgos (ISO japonesa `King of Fighters XI, The (Japan).iso`)
- `/DATA/ZDX/KOFXIBGM.AFS` (522.485.760 B, SHA-256 `b56c89c6…`, igual al del manifest del repo). El `.DAT` revisado antes era el de la ISO china.
- **Música de PS2: 88 pistas estéreo de más de 10 s (entradas 1, 2 y 173–258); 86 son de 48 kHz.** La de arcade son 37 pistas estéreo largas, todas a 24 kHz (30 con loop). Mismo codec ADX de 4 bits, bloques de 18 B.
- Las pistas de PS2 no marcan loop en la cabecera ADX. Duración y loop no bastan para emparejar: solo 3 de 37 a ±0,1 s. El apareo lo hace el usuario de oído.
- Intro: arcade `ADX0129` (29,84 s, 805.878 B) ↔ PS2 `e239` (30,79 s) y arrange `e240` (29 s).

## Herramientas (`dreamcast/audio-mapeo/`, `dreamcast/gdi-from-rom/audio_swap.py`)
- `inventario_adx.py`, `convertir_musica.py`: inventario y conversión a MP3 en `build/musica-mapeo/` (ignorado por git; material derivado de las ROM/ISO del usuario) con `mapa.csv` para anotar pares.
- `audio_swap.py`: `replace_files` (reempaquetado G1ROM con verificación archivo por archivo; sin cambios reproduce la imagen original byte a byte), `adx_v4_to_v3` (cabecera PS2 → arcade, solo sin loop) y `trim_adx`.
- `assemble.py` y `build_all.py` aceptan `--replace-file NOMBRE=RUTA` (repetible). El `track03` deja de ser el de referencia.

## Prueba
`ADX0129.ADX` ← `e239` (1.662.642 B, +856 KB): cupo porque el reempaquetador pasó 5 archivos de cut-in (`p_k_cut_03_01.lz`, `03_02`, `04_01`, `05_01`, `06_01`) al segmento siguiente (2,4 MiB libres). 662 archivos cambian de offset; el de la intro conserva el suyo. Segunda variante con `e240` (1.574.370 B).

## Toggle de la intro en el menú (implementado en el PC, sin probar en Flycast ni consola)
Opción **B: INTRO (ARCADE / PS2 / PS2 ARRANGE)** en la pantalla principal del loader; como Mad Gear, arranca siempre en ARCADE y no se guarda en la VMU. **Solo con `--driver own`.**
- **Disco:** `ADX0129.ADX` queda en su sitio con el arcade original rellenado con ceros hasta S (el mayor de los tres, redondeado a sectores: 1.662.976 B). Las copias PS2 y arrange, también rellenas a S, van al final de `track04` (tras el juego, antes del relleno final de 64 sectores). El record guarda un solo tamaño, por eso las tres miden S.
- **Driver (`gdrom_driver.S`):** tras calcular el sector, si `sel` ≠ 0 y el offset cae en `[lo, hi)`, el sector pasa a `base[sel] + ((off − lo) >> 11)`. El bloque `{magic 'INTR', sel, lo, hi, base1, base2}` está en `0x8C03F1B0` (zona muerta de AW, sin referencias externas). El builder escribe lo/hi/bases; el loader solo escribe `sel` (`apply_intro` en `apply_layer.h`, que valida el bloque y rechaza sin escribir).
- **Builder:** `--toggle-adx ADX0129.ADX=ps2.adx,arrange.adx` en `build_all.py`/`assemble.py` (compila el loader con `INTRO_TOGGLE=1`; `make_gdi.py` coloca las copias y rellena la tabla). Con `--no-build-loader` se usa el loader que haya en `dreamcast/loader/build/` (si quedó con el toggle, el menú lo muestra).
```sh
python3 -I dreamcast/gdi-from-rom/audio_swap.py ps2-adx --afs build/musica-mapeo/work/KOFXIBGM.AFS --entry 239 --out build/musica-mapeo/work/ADX0129_ps2_48k.adx
python3 -I dreamcast/gdi-from-rom/audio_swap.py ps2-adx --afs build/musica-mapeo/work/KOFXIBGM.AFS --entry 240 --out build/musica-mapeo/work/ADX0129_ps2arr_48k.adx
python3 -I dreamcast/gdi-from-rom/build_all.py --roms roms --out build/gdi-kofxi-toggle --driver own --toggle-adx "ADX0129.ADX=build/musica-mapeo/work/ADX0129_ps2_48k.adx,build/musica-mapeo/work/ADX0129_ps2arr_48k.adx"
```
- **Pruebas:** `test_own_driver.py` (6 nuevas: sel 0 intacto, mapa lineal de las copias, lectura multisector, fuera de rango intacto, flag ignorado, errores antes de la redirección; una mutación que quita el límite superior las hace fallar), `test_builder.py` (`apply_intro`: 3 selecciones y 9 rechazos). Comprobación de punta a punta con el GDI real: con sel 0, 1 y 2 el driver pide los sectores esperados (97173 en sitio, 450988 y 451800) y el disco los contiene (arcade, PS2, arrange; 4 posiciones cada uno).
- **Menú:** con 7 líneas el interlineado pasa a 24 px y el estado y el crédito bajan 8 y 4 px; sin el toggle el menú es el de antes.

## Corrección (24-nov): el offset llega relativo al record 3
Primera prueba en Flycast: con ARRANGE la intro sonaba como arcade 2 o 3 s y luego se «pegaba» repitiendo el último medio segundo; con la selección forzada en disco (`sel1`, `sel2`) y con una copia idéntica a la original (`inplace`, `same`) pasaba lo mismo.
- **Causa:** el juego llama al driver con `flag = 3` (`first_file_index`), y entonces `r6` es el offset **relativo al record 3** (la dirección absoluta menos `0x11000` = 34 sectores). La traza `KOFXI_CART_TRACE` lo confirma (`dma=0x08505800` absoluto, `2·foff = 0x084F4800`). La redirección comparaba ese `r6` con `lo`/`hi` absolutos: las primeras lecturas (hasta ~2,5 s) caían fuera del rango y sonaba arcade; las siguientes caían dentro, pero con 34 sectores de desfase.
- **Por qué no lo vieron las pruebas:** el banco usaba `flag = 0` y una prueba fijaba «flag ignorado» como correcto. Ahora la prueba pasa `flag = 3` con `r6 = abs − 0x11000` (como el juego), y una mutación que quita la suma falla 4 pruebas.
- **Arreglo:** con `flag ≠ 0` el driver suma `0x11000` a `r6` antes de comparar con `lo`/`hi` (`.Lrec3`). El FAD de las copias no cambia.
- Se rehízo `build/gdi-kofxi-toggle`. **Probado en Flycast (24-nov): PS2 y PS2 ARRANGE suenan completas.** Falta ARCADE (relleno de ceros) y consola.

## Qué no se sabe
- Que el juego lea la intro con un offset dentro de `[lo, hi)` tal como lo predice el contrato; si no, el toggle no hace nada (la prueba en Flycast lo muestra enseguida).
- Que el relleno de ceros tras el final de un ADX no moleste (la intro de PS2 ya entra en el tamaño exacto; las otras dos llevan relleno).
- Todo en consola (GDEMU).

## Pendiente
Extender a las pistas de gameplay cuando el usuario termine el mapeo; confirmar de oído calidad y velocidad.
