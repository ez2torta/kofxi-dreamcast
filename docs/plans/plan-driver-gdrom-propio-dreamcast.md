# Plan: driver de GD-ROM propio para la conversión AW→DC (sustituir los bytes de megavolt)

**Fecha:** 2026-11-23. **Estado:** R0 parcial, R2 y R3 hechos en el PC (**camino experimental aparte**, `make dc-gdi DC_DRIVER=own`; el camino antiguo/megavolt sigue siendo el predeterminado); R4 (consola) pendiente; R0b, R1, R5 y R6 sin hacer. **Rector:** plan maestro; frente lateral Dreamcast,
no abre otro ni cambia prioridades. Continúa [GDI desde ROM](plan-gdi-desde-rom-atomiswave.md); la conversión actual está desensamblada en
`dreamcast/gdi-from-rom/dc_conversion.S` (notas en `zone_notes.json`).

## Objetivo y límite honesto

Que el repositorio ya no dependa de los bytes de megavolt (dreamcast-talk.com) para la parte que sustituye al cartucho de Atomiswave: el
**driver de GD-ROM** (zonas `0x8C03E412`, `0x8C03F12A`, `0x8C03F21A`; ~1 KB) y la redirección de la ventana del cartucho.

Esto **no es clean-room**: ya vimos el desensamblado de megavolt. Lo que se busca es una **reimplementación independiente**, escrita a partir de
(a) el contrato que el juego exige, medido en el propio juego, y (b) la API pública de las syscalls del BIOS tal como la documenta KOS (BSD).
No se copian secuencias de instrucciones; el diseño del driver lo decide este plan. Aun así, **pedir permiso o aclarar la licencia con megavolt
sigue siendo la vía más limpia** y no se sustituye por este trabajo (decisión del usuario, fuera de alcance técnico).

## Motivaciones del usuario (2026-11-23)

1. **Carga más liviana y base para extender el juego.** Un driver propio puede ser la capa donde luego se redirijan lecturas a un filesystem
   interno (p. ej. un archivo por stage o personaje) en vez de leer la imagen plana de mask-ROM. Agregar stages o personajes **no** se resuelve
   solo con el driver: exige además tocar las tablas del juego (offsets de gráficos, sonido y datos), que es el trabajo grande.
2. **Input lag residual.** Hay sensación de lag en consola y es difícil medirlo en hardware original. **No se asume que el driver sea la causa**:
   en combate el juego casi no lee del disco; las candidatas más probables son la lectura del mando, el vsync y la sincronización de salida
   (ver [plan de input lag](plan-input-lag-dreamcast.md) y su [estudio estático](../research/runtime/dreamcast-input-lag-static-2026-11-15.md)).

## Qué hay que reemplazar (alcance)

| Zona | Tamaño | Qué es | Tratamiento |
|---|---|---|---|
| `0x8C03E412` | 614 B (≈200 B de código + literales) | init de la unidad y carga de 0x3000 B a `0x8C004000`; segunda rutina que reinicia | **reescribir** (R2) |
| `0x8C03F12A` | 38 B | envoltorio (tamaño ×64) | **reescribir** |
| `0x8C03F21A` | 354 B | lectura + espera (`0x8C03F2F8`) | **reescribir** |
| `0x8C0FBBCD`, `0x8C0FD125/195/255` | 19 B + 3×3 B | literal `0xA0200000` → `0xAC004000` | rehacer según el diseño propio (la dirección destino es decisión nuestra) |
| `0x8C0FBC5E/BD72/BDAC/BE2C` | 4×8 B | funciones de hardware Atomiswave a `rts` | re-derivar por análisis propio (R1): por qué hay que anularlas |
| resto (1–28 B) | ~20 zonas | `nop`/`clrt`/constantes | re-derivar una a una (R1) o conservar con razón documentada |
| entrada del mando (`0x8C0211E0..0x8C0212FC`) | 4 zonas | L/R y stick | **ya superadas por la capa de botones propia**; revisar solo lo que la capa no cubre (stick→cruceta) |

## Fases

**R0 — Contrato (PC, sin consola). Parcial: ver el [informe](../research/runtime/dreamcast-driver-gdrom-contrato-2026-11-23.md).** Hecho: contrato de las 5 entradas del DMA y mapa de llamadores; mapa AW→sector decodificado (adenda del informe); capa superior leída a nivel de entradas (adenda 2: gestor de streams; sin llamador por frame visible); faltan sus manejadores, los 0x3000 B de `0x8C004000` **son la NVRAM inicial** (adenda 4), el plazo de los loaders en ms y R0b (necesita ejecutar el juego: Flycast pendiente). Medir qué espera el juego: quién llama a `0x8C03E410`, `0x8C03F12A`, `0x8C03F218`, `0x8C03F2F8`
(xrefs en la ROM de AW + intérprete SH-4 de `test_layer.py`), con qué argumentos (r4..r7), qué devuelve, qué asume de la memoria
(`0x8C121E58` bandera, `0x8C148130/8150` estructuras, tamaño `0x3000`, `0x0FFEF000`) y si el juego llama al driver de forma síncrona o sondea.
Entregable: informe fechado con el contrato por función y los casos no resueltos. Criterio de salida: cada llamada del juego al driver tiene
firma y semántica documentadas o queda marcada como incógnita.

**R0b — ¿Puede el driver aportar al lag? (PC, parte de R0).** En el intérprete SH-4, registrar cuándo y cuánto bloquea cada llamada al driver
(`0x8C03E410`, `0x8C03F12A`, `0x8C03F218`, `0x8C03F2F8`) y si ocurre en combate o solo en cargas. Criterio: si no hay llamadas bloqueantes durante
el combate, el driver queda descartado como causa y el lag se sigue por el plan de input lag, sin condicionar R2.

**R1 — Re-derivación de las zonas pequeñas.** Para cada zona de 1–38 B: leer la función de AW, explicar qué hardware toca y decidir
(anular / sustituir / mantener). Entregable: `zone_notes.json` con cada nota pasada de «interpretación» a «verificado» o marcada incógnita.

**R2 — Driver propio. Hecho en el PC, experimental** ([informe](../research/runtime/dreamcast-driver-gdrom-propio-r2-2026-11-23.md)). Escribir en ensamblador SH-4 (o C compilado con `sh-elf-gcc`, sin KOS en tiempo de ejecución porque el juego ya sustituyó
al loader) la init y la lectura sobre las syscalls del BIOS (`0x8C0000C0`, comandos según KOS `cdrom.c`/`gdrom.c`). Debe respetar los timeouts de los loaders (adenda 3) y caber en las mismas
zonas de ceros (o en una zona nueva verificada sin uso, como se hizo con `0x8C010114`). Entregable: `dreamcast/gdi-from-rom/gdrom_driver.S` +
generador que lo inserta en vez de las zonas de megavolt.

**R3 — Pruebas en el PC. Banco hecho** (`sh4sim.py`, `gdrom_bench.py`, `test_gdrom_bench.py`; [informe](../research/runtime/dreamcast-driver-gdrom-banco-r3-2026-11-23.md)): ya ejecuta el driver de megavolt de referencia; falta correr la misma batería sobre el driver propio (R2). Extender el intérprete SH-4 con un **BIOS falso** (syscalls que sirven sectores de un track04 de prueba) y comprobar:
(1) mismo comportamiento observable (memoria destino y valores devueltos) que el driver de megavolt ante las mismas llamadas, incluyendo errores
(alineación, tamaño 0, fallo de la unidad); (2) no escribe fuera de sus zonas. Es diferencial: megavolt sirve de oráculo de comportamiento, no de
fuente.

**R4 — Consola (GDEMU).** Variante del GDI con el driver propio: debe arrancar igual que `gdi-kofxi`, llegar a combate y cargar sin
colgarse. Riesgos: tiempos del BIOS, lecturas en el límite del track (ver [fin de track](../research/runtime/dreamcast-loader-fin-de-track-gdemu-2026-11-23.md)),
diferencias GDEMU/unidad real. Mantener el GDI con la conversión de megavolt como retirada.

**R4b — Medición de lag (consola, independiente del driver).** Cámara a 240 fps filmando mando y pantalla, o un LED en el botón, y contar frames
entre pulsar y reacción; comparar el GDI actual contra la variante con driver propio y, si se puede, contra Atomiswave. Es la única forma de
saber si el driver cambia algo; sin esta medición no se declara mejora de lag.

**R6 — Filesystem interno (fase posterior, fuera del cierre de este plan). Capacidad medida en el [informe](../research/runtime/dreamcast-filesystem-g1rom-capacidad-2026-11-23.md): 28 records libres, ROM llena (0,06–2,4 MiB libres por segmento), 32 MiB de hueco de direcciones por banco.** El juego **ya tiene un filesystem** (`G1ROM FILESYSTEM`, records de 64 B; ver adenda 3 del [informe](../research/runtime/dreamcast-driver-gdrom-contrato-2026-11-23.md)), así que el trabajo es registrar un segundo driver o ampliar la tabla de records, no inventar uno. Solo después de R5: capa sobre el driver equivalente que mapea
rangos de la imagen de mask-ROM a archivos del disco. Requiere su propio plan (formato, tabla de rangos, herramientas de empaquetado y las
tablas del juego para stages y personajes nuevos). El driver de R2 debe dejar un punto de enganche claro (traducción de record/dirección de ROM →
sector); `0x8C03E7A6` está descartado (sin xrefs) para no rehacerlo.

**R5 — Cierre.** Si R4 pasa: interruptor de `build_all.py` (`--driver own|megavolt`), `NOTICE.md` actualizado (qué sigue siendo derivado y qué no),
informe fechado y plan maestro. Retirar `dc_conversion.json` solo cuando todas las zonas tengan sustituto verificado.

## Aceptación

- R0–R3 se pueden cerrar en el PC; **ningún cierre global sin R4** (consola). Un PASS en el PC no demuestra comportamiento runtime.
- La conversión de megavolt sigue disponible hasta el final; el driver propio entra como opción, no como reemplazo silencioso.

## Riesgos y preguntas abiertas

- **La «SRAM» de la conversión solapa el código** (adenda 4): `0x8C004000 + 128 KiB` pisa desde `0x8C010000`. **Acotado** (adenda 5): no hay test menu en el port y todos los datos reales terminan en `0x227A`. Falta una NVRAM inicial que no dependa del disco donante: se puede construir desde `rom_samples/saves/` (idioma, velocidad, free play y desbloqueos viven ahí).

- Contrato incompleto: si el juego usa el driver de una forma que R0 no ve (p. ej. interrupciones, DMA concurrente), el PC no lo detecta.
- Syscalls del BIOS: los códigos de comando exactos no están verificados contra el BIOS real; R0/R2 deben fijarlos con KOS como referencia.
- Estimación: R0 ≈ 1 sesión, R1 ≈ 1, R2–R3 ≈ 2, R4 depende de tu disponibilidad de consola.
- Decisión del usuario: se escribe el driver propio por las dos motivaciones de arriba, independientemente de contactar a megavolt (que sigue siendo recomendable para la licencia).

- Música PS2 / PS2 arrange en 31 pistas con zona virtual y redirección por FAD (24-nov): [informe](../research/runtime/dreamcast-musica-ps2-zona-virtual-2026-11-24.md). Estado: verificado en el PC, sin probar en Flycast ni consola.
- 27-nov: hipos en consola con la música alternativa según un tercero; alcance reducido en el [plan de música](plan-musica-dreamcast.md). La causa no está identificada.
