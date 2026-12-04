# Dreamcast: banco de pruebas del driver de GD-ROM (R3 del plan del driver propio)

**Fecha:** 2026-11-23. **Plan:** [driver de GD-ROM propio](../../plans/plan-driver-gdrom-propio-dreamcast.md). **Contrato:** [informe](dreamcast-driver-gdrom-contrato-2026-11-23.md).
**Código:** `dreamcast/gdi-from-rom/sh4sim.py` (intérprete SH-4 de enteros), `gdrom_bench.py` (programa DC en RAM simulada + BIOS falso), `test_gdrom_bench.py` (9 pruebas; `make dc-test`).

## Qué es
Un intérprete SH-4 mínimo (con ranuras de retardo, ganchos por dirección y error explícito ante instrucciones desconocidas) que carga el programa DC generado desde las ROM y **ejecuta el driver real de megavolt** (`init 0x8C03E410`, `read 0x8C03F218`, `wrap 0x8C03F12A`, `poll 0x8C03F2F8`) contra un BIOS falso que implementa las syscalls de GD-ROM con la numeración de KOS (`0` enviar, `1` consultar, `2` mainloop, `3` init, `6` transferencia DMA, `7` consultar DMA, `8` abortar; estado de comando `0` no existe, `1` procesando, `2` completado, `3` streaming). El «disco» es sintético: cada sector contiene su propio FAD, así que se ve de qué sector sale cada byte.
No es un emulador: no hay temporización, caché ni interrupciones, y solo lleva el subconjunto de instrucciones que usa el driver.

## Resultado: el modelo del contrato se confirma sobre el código real
| Comprobación | Resultado |
|---|---|
| Mapa dirección de ROM → sector (7 casos: bancos 0/1/2, huecos, `flag=3`) | coincide con la fórmula del informe (adenda 1) |
| `FAD(AW 0) − 45150` = `0x96000` y `FAD(0x0FFEF000, flag 3) − 45150` = `0x96000 + 7×32 MiB` | cabecera de `track03` y cola, respectivamente |
| Cantidad de sectores pedidos | **`(largo >> 11) + 1`**: el driver lee **un sector de más** |
| Errores | destino o largo no múltiplos de 32 → `−3`; DMA activo (`0x8C148150`) u operación ocupada (`0x8C148154`) → `−1` |
| Purga de caché | solo si el destino no es P2/P4 (`0xA0…`/`0xE0…`) |
| `poll` | `0` mientras el DMA sigue; al terminar aborta el comando, espera a que desaparezca y devuelve `1`, limpiando la bandera |
| `init` | bandera `0x12345678` en `0x8C121E58`; **una** lectura de `0x3000` B a `0x8C004000` (7 sectores, FAD de la cola); `−10` si `r5 = 0`; `−3` si `r5` desalineado; segunda llamada no vuelve a leer |
| `wrap` | multiplica record y cuenta por 64; contador `0` devuelve `0` sin leer |

## Hallazgos nuevos
1. **Lee un sector de más** (`(largo>>11)+1`), incluso con largo múltiplo de 2048. Explica por qué la **lectura al final del track** fallaba en consola (ver [fin de track](dreamcast-loader-fin-de-track-gdemu-2026-11-23.md)): el relleno de 64 sectores al final del `track04` y la cola de 8 sectores del `track03` cubren ese sector extra. **Un driver propio puede leer exactamente `largo/2048` sectores** y ahorrar una vuelta de lectura por llamada (más relevante si hay muchas lecturas pequeñas).
2. **`wrap` ignora el desplazamiento dentro del sector** (prueba `test_wrap_unaligned_record_reads_from_the_sector_start`): un record no múltiplo de 32 (64 B × 32 = 2048 B) devuelve los datos desde el inicio del sector, no desde `record × 64`. **No se sabe si algún llamador usa índices no alineados**: sus argumentos no están analizados (llamadores internos: `0x8C03E4CC`, `0x8C03E5A0`, `0x8C03EF7A`, `0x8C03F4D6`). Si alguno lo hiciera, el juego leería datos erróneos hoy; si no, es una limitación latente que el driver propio debe decidir si conserva o corrige.
3. **La espera es síncrona dentro de `read`:** el driver envía el comando, bombea el servidor hasta que el BIOS lo declara en *streaming* y recién ahí lanza la transferencia. `poll` luego consulta y aborta. Con el BIOS real la duración depende del GD-ROM/GDEMU; el banco no la mide.

## Límites
- Es el driver **de referencia** (megavolt). Todavía no existe el driver propio (R2): el banco está listo para correr la misma batería sobre él y exigir los mismos observables (pedido enviado, bytes copiados, valores devueltos, banderas).
- El BIOS falso se modeló con KOS y con el comportamiento que el propio driver necesita (por ejemplo, que `check` devuelva `0` tras completarse un comando). **No se verificó contra el BIOS real**; un comportamiento distinto en consola no lo detectaría esta prueba.
- No hay medición de tiempos, de caché ni de interrupciones; lo que depende de eso (R0b, plazos de los loaders) sigue sin cubrirse.
