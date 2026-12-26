# Loader mínimo de button config (GDI Dreamcast de KOF XI)

Plan: [plan-button-config-dreamcast](../../docs/plans/plan-button-config-dreamcast.md) (B2/B3).
Informe: [loader mínimo](../../docs/research/runtime/dreamcast-button-config-loader-2026-11-22.md).

Sigue el patrón de senkosp2dreamcast (`loader/main.c`, `kit/loader/handoff.S`): KOS arranca, se muestra
un menú, el juego se lee a RAM alta y `handoff.S` lo copia a `0x8C010000` y salta. El menú es de texto
(fuente de la BIOS) con la portada abajo a la izquierda. El Makefile la convierte desde `assets/cover_src.jpg` (NGBC: `cover_ngbc.jpg`) con Pillow;
sin ese archivo o sin Pillow el loader se compila sin portada. La capa de `../button-layer/layer.py` se aplica **a la copia en RAM**;
el disco no se parchea. Con menú el parche se aplica siempre (lleva el reset); con `LOADER_MENU=0` no se toca ni un byte.

```sh
source tools/kos/environ.sh
make -C dreamcast/loader                       # build/1ST_READ.BIN (+ layer_data.h generado)
gcc -o /tmp/t dreamcast/loader/test_apply.c    # prueba de apply_layer en el host
python3 -I dreamcast/loader/make_gdi.py --src "<carpeta GDI>" [--unpatch-layer] --out build/dc-loader-gdi
```

**NGBC:** `make -C dreamcast/loader GAME=ngbc` compila el mismo código con `game_ngbc.h` y deja `build_ngbc/1ST_READ.BIN`. Lo que cambia por juego
(título, sectores, magia de `web_cfg`, archivo de la VMU `NGBCLAYOUT`) está en `game_*.h`. No tiene cheats ni Mad Gear y su capa se aplica por zonas con
sumas de comprobación (`main_edits` en `gen_layer_header.py`).

Disco armado: `track03` igual salvo el largo del registro de `1ST_READ.BIN`; `track04` = loader
(256 sectores) + `track04` original del juego (LBA 450256 = FAD 450406) + **64 sectores de ceros de relleno**. El loader lee 640
sectores (`GAME_READ_SECTORS`): en la consola real (GDEMU) leer los últimos sectores del track devuelve basura sin error y
dejaba la cola del juego corrupta; no quites el relleno ni dejes datos pegados al final del track.
[Informe](../../docs/research/runtime/dreamcast-loader-fin-de-track-gdemu-2026-11-23.md). `LOADER_MENU=0 make` desactiva el menú.

Diagnóstico en hardware: `LOADER_STAGE=1|2|3 make` se detiene y pinta pantalla tras iniciar KOS / tras leer el juego / tras parchear.
El parche de la capa se escribe por el alias sin caché (P2) tras `dcache_purge_all`: por P1 el gancho no llegaba a la RAM en la consola real.
`diag-stage4-sumas.patch` (+ `gen_diag_truth.py`, acepta layouts y cheats) añade una etapa 4 que compara lo copiado a `0x8C010000` con las sumas reales del disco.

Dependencias: `handoff.S` de naomi-dc-port-kit / senkosp2dreamcast (MIT), **copiado sin cambios** en [`third_party/naomi-dc-port-kit/`](../../third_party/naomi-dc-port-kit/NOTICE.md) con su licencia y su origen; y KOS `705c8629`. Ya no hace falta clonar `senkosp2dreamcast/`.
Probado: carga y arranca en Flycast y en consola real con GDEMU; el menú completo y los cheats funcionan en hardware real.
El guardado en la VMU funcionó en consola según un reporte de tercero
relatado el 27-nov ([informe](../../docs/research/runtime/dreamcast-vmu-ranuras-2026-11-27.md)); los cambios de ese informe están sin probar en consola.

Menú: por jugador JAPAN (defecto) / CHILE / NEOGEO-CD / MEXICO / … / CUSTOM 1-2. `A` edita un CUSTOM: cualquier botón (A,B,X,Y,C,Z) -> LP,HP,LK,HK,E, las hotkeys HP+LP, HK+LK, LP+LK, HP+HK, COIN, NONE o STOCK. De fábrica Z = E y los CUSTOM en STOCK. COIN es opcional y pide compilar con `FREEPLAY=0` (ver `button-layer/README.md`).
L actúa como Z y R como C.

**Reset:** START+A+B+X+Y durante 1 s (mando del puerto A) vuelve al menú de la consola, en este menú y dentro del juego (`RESET_*` en `layer.py`).
**Logo en la VMU:** `vmu_logo.h`, en todas las pantallas LCD conectadas; se envía al abrir el menú y al arrancar el juego. Ninguno de los dos está probado aún en consola.

Los CUSTOM se guardan en la VMU; los guardados anteriores (versión 1) se convierten. Pruebas de host: `test_apply.c`, `test_builder.py`.

Pantalla: dos «cajitas» (P1 y P2) a la vez, cada una con la disposición de un stick (X Y Z arriba, A B C abajo).
Controles: izquierda/derecha cambia de jugador, arriba/abajo cambia el layout, `A` edita un CUSTOM, START arranca.
Editor: cruceta sobre la cuadrícula, `A` función siguiente, `X` anterior, `Y` reset a STOCK, `B` vuelve.
El dibujo vive en `menu_draw.h` (sin KOS). Vista previa en el host, con comprobación de límites de pantalla:
`gcc -o /tmp/prev test_menu_preview.c && python3 -I preview_menu.py /tmp/prev main out.png build/cover.rgb565`
(modos `main`, `main2`, `edit`; la fuente de la vista previa es una aproximación, la geometría es la real).

Guardado: los 2 slots CUSTOM y el layout elegido por jugador se guardan en la VMU como `KOFXILAYOUT` (23 bytes útiles en 1 bloque de 512;
formato en `layout_store.h`, con versión y suma de comprobación: un archivo corrupto se ignora entero). La lógica está en `vmu_io.h`.
Se lee al abrir el menú, de la primera VMU (A1, A2, B1…) que tenga un archivo válido. Se escribe al salir del editor y al pulsar START,
solo si algo cambió respecto de lo leído (o de los valores por defecto). Las VMU se vuelven a buscar en cada guardado: primero la ranura
usada antes, luego otra que ya tenga el archivo y por último las demás; si una está llena o falla se prueba la siguiente. La pantalla dice
la ranura (`SAVED TO VMU A2`). Errores: `NO VMU: NOT SAVED`, `VMU FULL: NOT SAVED`, `VMU A1 SAVE FAILED (código)`; si ocurren al pulsar
START se muestran 2,5 s antes de arrancar. Un mando o stick sin VMU no es un error mientras no haya cambios que guardar. Solo escribe su
propio archivo. Una VMU conectada con el menú abierto sirve para guardar, pero no se lee. `LOADER_MENU=0` no accede a la VMU.
Pruebas de host: `gcc -o /tmp/ts test_store.c && /tmp/ts` (formato) y `gcc -o /tmp/tv test_vmu.c && /tmp/tv` (ranuras, VMU simuladas).
La lectura/escritura real de la VMU no se puede probar en el host.

Base del juego: `make_gdi.py --src <carpeta>` acepta el GDI original (con `--unpatch-layer` si trae la capa) o el de Mad Gear
(`kofxi_madgear_gdi`, mismo `track03`, gancho y relleno intactos).

## Créditos y licencias

Loader y menú: Tortita (ez2torta) — https://github.com/ez2torta. `handoff.S` está copiado sin cambios desde
naomi-dc-port-kit / senkosp2dreamcast de CaptainKoffski (MIT); el patrón del loader sigue su `loader/main.c`.
Se compila con KallistiOS (BSD). La portada (`assets/cover_src.jpg`) es arte de SEGA / SNK Playmore; está versionada a petición del autor del repositorio y no es parte de la licencia del código (ver `NOTICE.md`).

## Cheats (experimental)

Tecla **Y** en el menú principal abre la lista: TIME STOP, SAME CHARS, ALL BOSSES, LEADER CMD, P1/P2 INF LIFE, P1/P2 INF SUPER, P1/P2 INF TAG. A conmuta, B vuelve, START arranca.
Siempre arrancan apagados y no se guardan. Sin ninguno activo el juego recibe exactamente el mismo parche que antes. Con alguno activo, los puertos C y D usan los
layouts de A y B. Detalles, evidencia y límites: [informe](../../docs/research/runtime/dreamcast-cheats-2026-11-22.md). Probado en hardware real.

## Mad Gear opcional (no incluido)

El soporte se compila solo si existe `madgear_data.h` en esta carpeta; ese archivo no se distribuye. Sin él, el menú no muestra la opción.
