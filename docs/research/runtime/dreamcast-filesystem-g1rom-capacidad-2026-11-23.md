# Dreamcast: capacidad del filesystem G1ROM y viabilidad de extender el juego (R6, estático)

**Fecha:** 2026-11-23. **Plan:** [driver de GD-ROM propio](../../plans/plan-driver-gdrom-propio-dreamcast.md) (motivo 1: agregar stages o personajes).
**Herramienta:** `dreamcast/gdi-from-rom/fs_capacity.py` (solo lectura, usa `src/g1rom_fs.py`). **Fuente:** las ROM descifradas de `decrypted/`. Nada se probó en consola ni en emulador.

## Medición

| Dato | Valor |
|---|---|
| Records (con cabecera) | 1060 (1057 archivos, 2 directorios `.`/`..`) |
| Tabla | 67 840 B usados de `0x11000` = 69 632 B reservados → **28 records libres** |
| Copias de la tabla | 3 (una al inicio de cada segmento: `0x00000000`, `0x06000000`, `0x0C000000`), con offsets relativos al segmento |
| Segmento 0 (mrom1-3) | 265 archivos, 95,3 MiB, libre al final **0,45 MiB** |
| Segmento 1 (mrom4-6) | 547 archivos, 95,3 MiB, libre al final **0,06 MiB** |
| Segmento 2 (mrom7) | 245 archivos, 29,3 MiB, libre al final **2,43 MiB** |
| Familias | 359 `.adx` (audio, 76,8 MiB), 303 `.lz` (29,5 MiB), 43 `.uni` + 43 `.pal` (personajes, ~60 MiB), cut-ins/ending/demos por personaje |

Los segmentos corresponden a **bancos de hardware**: los límites `0x06000000` y `0x0C000000` del buffer contiguo son los que `src/g1rom_fs.py` ya respeta al reempaquetar (los archivos no cruzan un hueco).

## Corrección al mapa de direcciones (informe del contrato, adenda 1)

La dirección que ve el juego es `banco × 0x08000000 + offset dentro del banco`, y cada banco solo tiene datos hasta `0x06000000` (3 mask-ROM de 32 MiB); entre `0x06000000` y `0x08000000` de cada banco hay **un hueco de 32 MiB de espacio de direcciones sin datos**. La conversión (restar `0x02000000` desde `0x08000000` y otro desde `0x10000000`) comprime esos huecos al aplanar las ROM en el disco. Esto coincide con los límites del empaquetador y con la fórmula de Flycast (`dma_offset += bank × 0x08000000`).

## Qué implica para agregar contenido

1. **La ROM está llena.** Un personaje con UNI + PAL pesa 1,2–1,9 MB, más cut-ins y voces; los huecos libres (0,45 / 0,06 / 2,43 MiB) apenas permiten uno por segmento, y solo en el segmento 2. Reemplazar un archivo por otro **más grande** tampoco cabe sin mover el resto (el repack ya reordena).
2. **La tabla tiene 28 records libres** (y hay que mantener las tres copias coherentes). Un personaje suma varias decenas de archivos (`ADX…`, `p_*_cut_*`, `win_c_*`, `dmo*`), así que se agota rápido; ampliar la tabla desplaza el inicio de los datos (`0x11000`) y, con él, todos los offsets de cada segmento.
3. **El disco sí tiene espacio.** Un GD-ROM ronda 1 GB; `track03` ocupa ~224 MiB. El **driver propio es dueño del mapa dirección → sector**, así que puede enviar los huecos de direcciones (32 MiB por banco) a datos extra del disco. *Hipótesis sin verificar:* el juego acepta offsets de record dentro de esos huecos (la fórmula del hardware enmascara con `0x07FFFFFF`, lo que lo permitiría hasta 128 MiB por banco) y no los rechaza antes de llegar al driver.
4. **Lo difícil no es el almacenamiento.** Un personaje nuevo exige además tocar las tablas del juego (cantidad de luchadores, pantalla de selección, equipos, voces, cut-ins, IA, datos de movimientos). No hay evidencia en este análisis de cuántas de esas tablas están fijas en el ejecutable; es el trabajo grande que ya se anticipaba en el plan del port PS2 (espacio en ROM: «alta»).

## Opciones para R6, de menor a mayor esfuerzo

- **A. Solo reemplazos de igual o menor tamaño** (ya posible con el empaquetador): retexturizar, cambiar paletas, recortar audio. Sin driver nuevo.
- **B. Registros nuevos en los huecos de la tabla (28)** + datos en el disco fuera de las ROM, con el driver propio mapeando los huecos. Permite un stage o un personaje pequeño si el juego lo deja registrar.
- **C. Tabla ampliada** (más de 28 records) con reubicación completa de segmentos. Cambia todos los offsets; solo con el empaquetador y con pruebas de equivalencia de lectura.
- **D. Un segundo driver de filesystem** registrado por nombre (`0x8C0390FC`, id `0x900`) como el de `G1ROM FILESYSTEM`: la vía más limpia a largo plazo, pero depende de entender el registro de drivers y el despacho por modo (aún sin analizar en detalle).

## Límites

Todo es estático. No se verificó que el juego acepte offsets en los huecos, ni cuántas tablas del ejecutable fijan el número de personajes o stages. Recomendado antes de invertir en B o D: un experimento en Flycast que agregue un archivo cualquiera a un hueco y lo lea por `MPR_FILE`.
