# Dreamcast: contrato del módulo de ROM/DMA de Atomiswave (R0 parcial del driver propio)

**Fecha:** 2026-11-23. **Plan:** [driver de GD-ROM propio](../../plans/plan-driver-gdrom-propio-dreamcast.md). **Herramienta:** `dreamcast/gdi-from-rom/r0_scan.py`.
**Método:** desensamblado estático del programa **de Atomiswave** (`ax3201p01.fmem1.dec`, +0x100) con `sh-elf-objdump`. No se ejecutó nada ni se probó en consola.

## Hallazgo principal

La conversión de megavolt no reemplaza «un acceso al cartucho»: reemplaza la **capa inferior de un módulo de ROM del juego** (`0x8C03E410..~0x8C040000`),
que en Atomiswave habla con el hardware por DMA. En el original la entrada del DMA usa los registros `0xA05F7404` (dirección destino, `GDSTAR`),
`0xA05F7408` (longitud, `GDLEN`), `0xA05F740C` (dirección), `0xA05F7414` (habilitar), `0xA05F7418` (estado/arranque) y `0xA05F700C` (campo de
dirección en la ROM, escrito como halfword). La conversión mantiene el resto del módulo y sustituye solo esa capa por lecturas del GD-ROM.

## Contrato medido (versión Atomiswave; es lo que el driver DC debe cumplir)

| Entrada | Dirección | Firma observada | Comportamiento (AW) |
|---|---|---|---|
| `init` | `0x8C03E410` | `r4`, `r5` = búfer de trabajo alineado a 32 | Si ya inicializado (`[0x8C121E58] == 0x12345678`) devuelve 0; `r5 == 0` → −10; `r5` desalineado → −3. Programa el DMA, limpia las banderas `0x8C148150/54/5C`, arma una estructura en `0x8C148138..` (con `r4`/`r5`), hace `memset` de `(r4+1)*64` bytes y llama a funciones de ROM (`0x8C021DFE`…). Único llamador externo: literal en `0x8C01FF84` |
| `dma_start` | `0x8C03F12A` | `r4` = destino (alineado a 32), `r5` = dirección en ROM (halfword), `r6` = largo en unidades de 64 B | −1 si el DMA está ocupado (banderas `0x8C148150/54`), 0 si `r6 == 0`, −3 si desalineado; si el destino no es P2/P4, purga la caché; programa `GDSTAR/GDLEN/GDDIR/GDEN`, arranca el DMA y devuelve 0 de inmediato (**asíncrono**) |
| `cancel` | `0x8C03F364` | — | Pone `GDEN = 0` y limpia `0x8C148150` |
| `poll` | `0x8C03F374` | — | Devuelve 1 cuando `GDST` bit 0 está limpio (terminó) y deja el DMA y la bandera en reposo; 0 mientras sigue |
| (reset de ack) | `0x8C03FBD4` | `r4` | Escribe `0xA05F7000/7004/7080` y guarda `r4` en `0x8C148140` |

En la versión DC (megavolt) `dma_start` pasa a ser un envoltorio de 38 B que convierte (`r6·64`, `r5·64`) y salta a un lector (`0x8C03F218`) que
usa las syscalls del BIOS (comando 28, mainloop, consulta) y **espera dentro de la llamada**; `poll` y `cancel` hablan con el BIOS en vez de con `GDST`.

## Lo que esto cambia en el plan

1. **El contrato es chico y claro**: 5 entradas con semántica de DMA asíncrono (iniciar → sondear → cancelar), no un sistema de archivos. El driver propio
   puede cumplirlo con una interfaz mínima.
2. **El módulo tiene una capa superior sin tocar** (`0x8C03E678..0x8C040000`): muchos punteros a función desde `0x8C0201xx..0x8C024Dxx` y tablas en
   `0x8C121E64..` apuntan a ella. Es el candidato natural para el **filesystem interno** (R6): ya existe una capa que traduce «qué dato» a
   «qué rango de ROM», y el driver solo ve rangos. Hay que leerla antes de decidir dónde enganchar.
3. **Los llamadores de bajo nivel son internos al módulo**: `dma_start` se llama por `bsr` desde `0x8C03E4CC`, `0x8C03E5A0`, `0x8C03EF7A`, `0x8C03F4D6`;
   `poll` desde `0x8C03E564`, `0x8C03E604`, `0x8C03EFC8`, `0x8C03F514`, `0x8C03F854`, `0x8C03FB28`. Ninguna instrucción fuera del módulo los llama directo.

## Límites (no establecido)

- **R0b sin cerrar:** no se sabe si el módulo se usa durante el combate. Hay muchos llamadores externos vía punteros a función; separar los de carga de los de
  combate exige ejecutar el juego (emulador o traza en consola) o seguir esos punteros a mano.
- Los códigos de comando del BIOS que usa la conversión (24, 28, y los de `r7`) coinciden con los nombres de KOS (`CMD_INIT`, `CMD_DMAREAD_STREAM`), pero no
  se verificaron contra el BIOS.
- No se identificó qué significa la dirección en ROM (`r5`, unidades) más allá del uso aritmético; el mapa AW→sector está en literales de `0x8C03F2E8..0x8C03F350`
  que no se han decodificado.
- Todo es estático; ninguna conclusión de comportamiento en runtime.

## Adenda: mapa dirección de ROM → sector (decodificado, estático)

Del lector de la conversión (`0x8C03F218`) y sus literales (`0x8C03F2E8 = 0xB18A`, `0x8C03F348 = 0x08000000`, `0x8C03F34C = 0x10000000`, `0x8C03F350 = 0x02000000`):

```
off  = dirección de ROM de Atomiswave (bytes)
r    = off - 0x02000000 si off >= 0x08000000, y otro -0x02000000 si off >= 0x10000000
FAD  = 0xB18A + (34 si flag != 0) + (r >> 11)          # 0xB18A = 45450 = 45000 + 150 + 300 (cabecera de track03)
```
Verificado con aritmética sobre la estructura del track03 (cabecera 0x96000 + `mrom1..7` de 32 MiB contiguas + cola de 8 sectores):
- AW `0x00000000` → byte `0x96000` de track03 = inicio de `mrom1`.
- AW `0x08000000` → `0x6096000` = inicio de `mrom4`; AW `0x0E000000` → `0xC096000` = inicio de `mrom7`.
- **Interpretación:** el espacio de Atomiswave tiene `mrom1..3` en `0x00..0x06000000`, un hueco de 32 MiB en `0x06000000..0x08000000` y `mrom4..7` desde `0x08000000`; la conversión comprime el hueco.
- `init` lee 3 KiB×4 = `0x3000` B desde AW `0x0FFEF000` con `flag = 3` (suma 34 sectores): cae en `0xE096000`, es decir **la cola de 8 sectores de track03** (`track03_tail`), que viene del disco donante. Esa cola tiene 669 bytes distintos de cero y empieza (en +0x20) con `67452301 f800f0f0…` (el valor inicial de MD5 y datos con aspecto de firma/hash). Se copia a `0x8C004000`, dirección que el programa de Atomiswave ya usa (`0x8C010460` y `0xAC004000` en `0x8C039988/9E4/A18`, `0x8C04B29C`).

**Incógnita nueva para el driver propio:** no se sabe si el juego inspecciona esos `0x3000` bytes. Si los verifica, el contenido donante importa (y el GDI «desde ROM» depende de la plantilla); si no, bastaría con rellenar `0x8C004000`. Se resuelve ejecutando el juego (Flycast: vigilar lecturas de `0x8C004000..0x8C007000`) o rastreando los lectores de esa zona.

## Adenda 2: la capa superior es un gestor de streams (estático)

Los puntos de entrada del módulo que llama el resto del programa son, en la capa superior (`0x8C03E678..`):

- **`0x8C03E69A` = bombeo (`pump`).** Con un guardia de reentrada (`[0x8C121E5C]`), recorre hasta `[0x8C14815C]` **streams** (ranuras de `0x118` B a partir de `0x8C148160`, máximo 8 según la comprobación de `0x8C03E7D4`) y, según el tipo de cada una (1, 2 o 4), llama a su manejador (`0x8C03F406`, `0x8C03F664`, `0x8C03F92A`), que a su vez usa `dma_start`/`poll`. Si un manejador completa, retira la ranura.
- **`0x8C03E7A6` = abrir stream:** busca una ranura libre (`0x8C03F3A6`), la inicializa y devuelve su índice + 1 (−9 si ya hay 8).
- **`0x8C03E678` = cierre:** cancela el DMA, llama a `0x8C0394B4`, restablece la configuración y limpia `[0x8C121E58]`.
- Hay una tabla de punteros en `0x8C121E64..0x8C121E80` hacia `0x8C03FE52`, `0x8C040130`, `0x8C03FF70`, `0x8C03FF26`, `0x8C03FFFA`: otras entradas, sin leer.

**Quién bombea (R0b, parcial):** la envoltura del bombeo (`0x8C020152`) solo se referencia desde la función `0x8C01EB70`, un **bucle de espera acotado** (hasta `0x2710` iteraciones con retardo `0x0000C350`) que llama al bombeo y a otras rutinas; la del cierre (`0x8C020144`) solo desde `0x8C05AA08`. Además `0x8C03E69A` aparece como literal en `0x8C020840` y `0x8C020AF0` (funciones de stream que lo llaman por su cuenta). **No se encontró un gancho de vblank o de bucle por frame que lo llame directamente**, lo que sugiere (sin demostrarlo) que el módulo se usa en esperas de carga, no cada frame de combate.

**Para el filesystem (R6):** dos puntos de enganche candidatos: (1) traducción en `dma_start` (lo que ve el driver: dirección de ROM → sector, ya decodificada), que no cambia el juego; (2) la apertura de stream (`0x8C03E7A6`), que recibe lo que el juego quiere abrir y permitiría resolverlo a un archivo. La opción (1) es la mínima; la (2) necesita saber qué es el argumento `r4` de `0x8C03E7A6`.

**Límites:** conclusión estática. No se leyeron los manejadores `0x8C03F406/F664/F92A` ni la tabla `0x8C121E64`. Que el bombeo no tenga llamador por frame en el código visible no excluye llamadas indirectas (punteros a función en tablas de datos).

## Adenda 3: cruce con la decompilación de `cart_io` (fuente: `docs/decomp/kofxi/cart_io.md`, `docs/research/rom/pk-lz-pal.md`)

Lo anterior se hizo por desensamblado propio; la decompilación del repo ya tenía este módulo mapeado, con **trazas de Flycast** de sesiones previas. Se cruzó y **corrige** lo siguiente.

### Correcciones a las adendas 1 y 2
| Antes dije | Según la decompilación | Evidencia |
|---|---|---|
| «módulo de ROM/DMA», `poll` = `0x8C03F374` | `0x8C03F374` es `cart_io_dma_abort_if_idle`: si `GDST` bit 0 está limpio aborta y devuelve 1 (equivale a «terminó»). `0x8C03F364` = `cart_io_dma_abort` | lote 1, confianza A |
| `dma_start` toma «dirección en ROM» en `r5` | `0x8C03F12A` = `cart_io_start_mpr_record_dma(dest, record_index, record_count)`: `r5` es un **índice de record MPR** (halfword, registro `0xA05F700C`), `r6` cuenta de records de 64 B | lote 2, A |
| `0x8C03F218` es «lo que megavolt escribió» | En Atomiswave `0x8C03F218` **ya existía**: es el **loader `MPR_FILE`** (escribe `AW_MPR_FIRST_FILE_INDEX 0xA05F7010` y `AW_MPR_FILE_OFFSETL/H 0xA05F7014/18`). La conversión sustituye su cuerpo | `cart_io.md` y runtime de `pk-lz-pal.md` |
| «bloque de 34 sectores si `flag ≠ 0`» | Es el `first_file_index = 3`: el record 3 tiene `FILE_ABS_OFFSET = 0x11000` = 34 sectores. `flag` es ese índice (se observó siempre `3`) | `pk-lz-pal.md`, runtime |
| capa superior = «gestor de streams con ranuras de `0x118` B» | `0x8C03E69A` es el **dispatcher por modo** (global `0x8C03E740`: 1 = loader EPR `0x8C03F406`, 2 = MPR_FILE `0x8C03F664`, 4 = `0x8C03F92A`); las ranuras de `0x118` B viven en `0x8C148160` (`memset` de `0x8C0` B = 8 ranuras). La tabla de **handles** es otra: `0x8C148148` = `0x8C166A80`, 9 entradas de `0x40` B (`CartIoHandle`) | `cart_io.md`, runtime |
| «abrir stream `0x8C03E7A6` como posible enganche del filesystem» | **`0x8C03E7A6` no tiene ningún xref** (ni computado ni DATA); candidata a código muerto. **Descartado como enganche** | `cart_io.md`, dudas abiertas #2 |

### Hallazgos nuevos que pesan en el plan
1. **El juego ya tiene un filesystem**: `cart_io` se registra por nombre como **`G1ROM FILESYSTEM`** (literal en `0x8C10BAFC`, `strncmp` en `0x8C03E576`) en un registro de drivers de filesystem
   (`0x8C0390FC(0x900, 0x8C03E69A, 0x50)`). Los archivos se resuelven por un **record de 64 B** (`FS_RECORD`) con `FILE_ABS_OFFSET`; el juego lee siempre desde el record inicial 3 con
   un offset en palabras (`dma_offset = mpr_offset + record_abs + 2·mpr_file_offset`, banco aparte). Hay un extractor del FS en el repo (`fs_extracted`, `scripts/report_lz_ranges.py`).
   → Para el motivo 1 (agregar stages/personajes) **no hace falta inventar un filesystem**: el candidato natural es **registrar un segundo driver** (p. ej. «DC GDROM FILESYSTEM») o ampliar la tabla de records, con el driver propio resolviendo record → sector.
2. **Los loaders tienen timeout**: los tres (`F406`, `F664`, `F92A`) miden con `timer_get_ticks`/`timer_elapsed_ticks`/`timer_scale_ticks`. Un driver más lento que ese plazo hará fallar la carga aunque funcione: **restricción de R2** (medir cuánto dura la espera del DMA y respetarla).
3. **Contención observada en runtime** (300 impactos del *acquire* `0x8C03F000`, todos con DMA en vuelo): el juego **gira en espera activa** mientras hay un DMA del cartucho en curso. Es una espera de carga, no un coste por frame; sin cifras de tiempo real (el emulador iba con depurador).
4. **`0x8C03F218` en el original** es la ruta `MPR_FILE`; la ruta **EPR (modo 1) nunca se vio disparar** en runtime. El driver propio puede centrarse en `MPR_FILE` y `start_mpr_record_dma`, con EPR como incógnita.
5. **Falta runtime** (según `cart_io.md`): el banco de mask-ROM usado **en partida** (en boot es 0), `0x8C021DFE/E08/E0E` (módulo `0x8C02xxxx`, sin identificar) y la estructura de `0x8C148160`.

### Consecuencia para el lag (R0b)
Sin cambios en la conclusión: la decompilación y las trazas muestran esperas **de carga**, no un coste por frame; falta medir si el módulo corre en combate. Lo único nuevo es que la espera activa del candado existe y se prolonga mientras hay DMA, lo que sería un candidato **solo si** se cargara en combate.

## Adenda 4: los `0x3000` bytes de `0x8C004000` son la imagen inicial de la SRAM de respaldo (estático)

**Qué es `0xA0200000`.** Los cuatro literales que megavolt cambia a `0xAC004000` (`0x8C0FBBCC`, `0x8C0FD124`, `0x8C0FD194`, `0x8C0FD254`) son la **SRAM de respaldo de Atomiswave, de 128 KiB**:
- `0x8C0FBBA4` hace `memset(0xA0200000, 0, 0x20000)` (borrado completo; su único uso es un literal en una tabla, `0x8C114E2C`).
- `0x8C0FD108` (escritura) y `0x8C0FD19C` (lectura) comprueban `offset + largo < 0x20000`, un candado de estado (`0x8C0FD2F8`) y copian con `memcpy` (`0x8C0FC7E0`) hacia/desde `0xA0200000 + offset`. La escritura se referencia desde unos 24 sitios (ajustes, estadísticas y similares).
- La conversión la redirige a RAM (`0xAC004000` = alias sin caché de `0x8C004000`) y `init` copia ahí `0x3000` bytes **de la cola de `track03`** (`0x0E096000`).

**Qué son esos bytes.** Doce bloques de datos (`0x20..0x16E`, `0x1D4..0x27D`, … `0x2204..0x227A`; 669 bytes distintos de cero de 12288) con valores repetidos y aspecto de sumas de verificación: coherente con una **imagen de NVRAM por defecto** que el juego considera válida. Los números `67452301`/`f800f0f0` son datos, no el MD5 inicial (no hay ese literal en el código).

**Conclusión (A para el uso, M para el contenido):**
1. El juego **sí usa** esos bytes: toda lectura de ajustes pasa por esa SRAM. El contenido importa; un bloque inválido puede hacer que el juego reinicialice su NVRAM. No se ha comprobado cómo valida (falta analizar las rutinas de checksum o ejecutar).
2. **Riesgo estructural de la conversión:** la «SRAM» en `0x8C004000` mide 128 KiB sobre un hueco de RAM que **solapa el código del juego desde `0x8C010000`** (`0x8C004000 + 0xC000`). Un `memset` completo (`0x8C0FBBA4`, p. ej. «borrar memoria» del menú de servicio) o una escritura a offset ≥ `0xC000` destruiría código. El uso real parece quedar por debajo de `0x3000`, pero no está probado.
3. **Independencia del GDI donante:** el GDI «desde ROM» sigue dependiendo de una imagen de NVRAM que no sale de las ROM (la cola de la plantilla). Alternativas: una NVRAM generada por Flycast (archivo `nvmem` del juego tras un primer arranque) o fabricada a mano una vez entendido el formato.
4. **Oportunidades** (no pedidas): esa imagen contiene los ajustes por defecto (dificultad, rondas…), y la SRAM en RAM podría persistirse en la VMU como ya se hace con el layout.

### Timeouts (punto 2, parcial)
En el loader `MPR_FILE` (`0x8C03F664`, lazo en `0x8C03F854`): tras cada sondeo fallido lee el reloj (`0x8C021DFE` → `0x8C021E08` → `0x8C021E0E`) y compara el tiempo escalado con **`100 × [sp+20]`** (valor que luego pasa como `r6` al lector), y al excederlo hace `dma_abort`, marca el error `-4` en el handle y devuelve 1. Es decir, el plazo es **proporcional a un parámetro de la petición**. **No se pudo obtener el plazo en milisegundos**: faltan las unidades de `0x8C021E0E` (`timer_scale_ticks`) y el significado exacto de ese parámetro. Para R2 basta saber que (a) existe un plazo proporcional al tamaño, (b) al vencer el juego aborta con `-4`, y (c) falta medirlo.

## Adenda 5: la NVRAM inicial frente a los saves del repositorio (datos del usuario + medición)

**Dato del usuario (2026-11-23):** en el port Dreamcast **no se puede entrar al test menu**, así que el borrado completo de la SRAM (`0x8C0FBBA4`) no es alcanzable por el usuario. Lo importante que guarda la SRAM: **idioma** (inglés/japonés/español), **velocidad del juego**, **free play sí/no** y los **desbloqueos de subjefes y jefes**.

**Medición (estática, este repositorio).** Hay cuatro saves de Flycast de 128 KiB en `rom_samples/saves/` (`kofxi.zip.nvmem.default.spanish`, `…unlocked.spanish`, `save_locked.nvmem`, `save_unlocked.nvmem`) y la flash `recomp/defaults/kofxi_unlocked_console_flash.bin` (otra cosa: flash de la BIOS de consola, no la SRAM).
- **Todos los datos de los saves están en `0x0000..0x227A`** (último byte distinto de cero `0x227A` en los cuatro). Los `0x3000` que carga el loader cubren todo; no se pierde nada por truncar a `0x3000`, y el riesgo de solape con el código (adenda 4, punto 2) queda **acotado**: el contenido real termina muy por debajo de `0xC000`.
- **La cola de la plantilla tiene la misma estructura que esos saves**: los mismos 12 bloques y casi los mismos límites que `unlocked.spanish`. Difiere de `unlocked.spanish` en 256 bytes y de `default.spanish` en 228 (de 12288): es un save casi «desbloqueado, en español», con contadores y sumas distintos. Es decir, **la plantilla es, en la práctica, un save propio del usuario y no un dato del disco de Sega**; se puede reconstruir desde `rom_samples/saves/` y dejar de depender de la cola del donante.
- Entre `default` y `unlocked` hay 215 bytes distintos repartidos en ~26 grupos (`0x26..0x29`, `0x34..0x53`, `0x2C0..0x2E0`, …, `0xFB0..0xFC0`): los desbloqueos tocan **varios bloques con redundancia/suma**, no un solo byte.

**No sabemos aún** qué byte es idioma, velocidad, free play o cada desbloqueo, ni cómo se calculan las sumas de cada bloque. Hay trabajo previo en `scripts/sprites/_save_analysis.py` y compañeros (mapa parcial de «GS Page», botones, `TIME RELEASE TYPE`) pero sin confirmar para este fin.

**Qué abre:**
1. **GDI independiente del donante:** generar la NVRAM inicial desde un save del repo (p. ej. `unlocked.spanish` recortado a `0x3000`), con su prueba, y sacarla de `templates/`.
2. **Menú del loader:** opciones de idioma, velocidad, free play y desbloqueos que escriban en la imagen antes de lanzar. **Requiere** mapear los campos y recalcular las sumas; hasta entonces solo se podría **elegir entre saves completos** (p. ej. «todo desbloqueado» / «de fábrica», español / inglés / japonés) sin tocar bytes sueltos.
3. **Persistencia en VMU** de esa imagen, como ya se hace con el layout.
