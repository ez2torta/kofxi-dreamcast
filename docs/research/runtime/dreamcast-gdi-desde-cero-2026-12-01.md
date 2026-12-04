# GDI de Dreamcast sin piezas de un GDI donante (prototipo, 2026-12-01)

**Pregunta:** ¿se pueden reemplazar las cuatro plantillas de `dreamcast/gdi-from-rom/templates/` por contenido generado?
**Resultado:** el disco se arma. **No se probó el arranque** en emulador ni en consola. No se cambió el pipeline.

## Qué se genera
| Pieza | Plantilla actual | Prototipo |
|---|---|---|
| `IP.BIN` (sectores 0–15 de `track03`) | del disco donante | `makeip` de KOS (`tools/kos/utils/makeip`), título propio, `GD-ROM1/1`, periféricos `0619810` |
| ISO9660 de `track03` | del donante, con `0GDTEX.PVR` | escrito por el script; solo `1ST_READ.BIN` (LBA 450000), sin carátula |
| `track01` | del donante | ISO9660 vacío, 300 sectores |
| `track02` | audio del donante | 526 sectores de silencio |
| cola de `track03` (16 KiB) | NVRAM del juego | ceros |

La cola es una imagen de NVRAM: sus primeros 16 KiB coinciden en 16113–16160 de 16384 bytes con los saves de `rom_samples/saves/`.

## Receta
En este repositorio: `make dc-gdi TEMPLATES=generated` ([`gen_templates.py`](../../../dreamcast/gdi-from-rom/gen_templates.py)).

## Verificado en la copia
- `build_all.py` termina sin cambios en sus scripts.
- Las siete mask ROM en `track03` desde `0x96000` son idénticas a las descifradas.
- Los 582 sectores del juego en `track04` dan el SHA-256 de referencia (`93c36dae…`); el relleno final es de ceros.
- `isoinfo` lee el volumen «KOF XI» y el directorio tiene `1ST_READ.BIN` en el LBA 450000.

## Límites
- Sin probar: que la BIOS o GDEMU acepten el `IP.BIN` de `makeip`, que el juego arranque con la NVRAM en cero y que nada lea las piezas quitadas.
- La conversión AW→DC (`dc_conversion.json`, de megavolt) sigue siendo necesaria y versionada.
- `makeip` incluye en su salida el código de arranque mínimo que usa el homebrew; se genera en la máquina del usuario, no se versiona.
- `madgear_data.h` (Mad Gear) sigue derivado de un GDI; derivarlo de las ROM no se intentó.
