# GDI de Dreamcast armado desde las ROM de Atomiswave (2026-11-23)

Plan: [plan-gdi-desde-rom-atomiswave](../../plans/plan-gdi-desde-rom-atomiswave.md). Código: [`dreamcast/gdi-from-rom/`](../../../dreamcast/gdi-from-rom/README.md).
**Verificado en el PC; sin probar en consola con el nombre de volumen nuevo.**

## Hallazgos: de qué está hecho el GDI de KOF XI

| Pieza | Contenido | Cómo se comprobó |
|---|---|---|
| `track03.iso` (235 511 808 B) | `0x96000` B de cabecera (IP.BIN en los sectores 0 a 7 y 11 a 12; ISO9660 en 16 a 85) + `mrom1..7` **descifradas y concatenadas** (7 x 32 MiB) desde `0x96000` + 8 sectores de cola | cada `mromN.dec` comparada con el disco: idénticas byte a byte |
| `0GDTEX.PVR` | es esa concatenación de mask-ROM (nombre heredado del disco donante), no texturas | ídem |
| `track04.iso` | `fmem1` descifrado (`track04[off] = fmem1.dec[off + 0x100]`, 1 189 920 B) con una conversión a Dreamcast y 2016 B de ceros | SHA-256 `93c36dae…` reproducido |
| conversión a DC | 29 zonas / 1183 B distintos (28 zonas / 1272 B al unir a ≤ 8 B): entrada Maple, acceso al GD-ROM, literales; incluye código nuevo en `0x8C03E410..0x8C03E678` (616 B) y `0x8C03F218..0x8C03F37C` (356 B) | diff contra `fmem1.dec` (SHA-256 `6374d8cf…`) |
| disco donante | el volumen ISO dice **METAL SLUG 6**; el IP.BIN dice «King of Fighters XI» (fecha 20051026). El nombre aparece 2 veces en la cabecera de `track03` y 2 en `track01` | lectura del PVD (volumen, conjunto de volúmenes) |
| `track01.iso` | 300 sectores, 9 distintos | análisis de sectores |
| `track02.raw` | 526 sectores de 2352 B, 281 distintos (271 KB comprimido) | ídem |
| ROM | `mrom1..7` y `fmem1` van cifradas con clave `0xD3`; `src/kofxi_tool.py` ya trae SHA-256 de cada una cifrada y descifrada | `roms.py` las verifica antes y después |

Autoría de la conversión: **megavolt (dreamcast-talk.com)**. Procedencia y licencias: [NOTICE.md](../../../dreamcast/gdi-from-rom/NOTICE.md).

## Receta

```sh
source tools/kos/environ.sh
make dc-gdi                       # roms/ -> build/gdi-kofxi   (o: python3 -I dreamcast/gdi-from-rom/build_all.py --roms roms --out ...)
make dc-test                      # pruebas del PC; no necesita ningún GDI
```

1. `roms.py`: descifra y verifica las 8 ROM (57 s la primera vez, caché en `build/gdi-from-rom/cache`).
2. `dc_conversion.py`: aplica las zonas al `fmem1` descifrado, comprobando cada byte esperado y el SHA-256 final.
3. `assemble.py`: `track03` = plantilla de cabecera + mask-ROM + plantilla de cola; `track01`, `track02` y `.gdi` desde plantillas; renombra el volumen (22 bytes).
4. `dreamcast/loader/make_gdi.py`: loader (256 sectores) + juego + 64 sectores de relleno, y ajusta el largo de `1ST_READ.BIN` en `track03`.

## Resultados

- Con `--keep-donor-volume`: `track01`, `track02`, `track03` **idénticos byte a byte** al GDI de referencia; `track04` con el SHA-256 de referencia.
- Con «KOF XI»: idéntico al GDI `gdi-triggers` (el que se probó en consola con menú, cheats, gatillos y Mad Gear) salvo 22 bytes del volumen.
- `make dc-test` pasa sin depender del GDI: el `track04` original que necesitan las pruebas del código real del juego se genera desde las ROM.
- 7 pruebas propias (`test_gdi_from_rom.py`): forma de la tabla, reproducción del `track04`, rechazo de otra ROM sin escribir, integridad de plantillas, renombrado del volumen, y base con el volumen donante igual a la referencia (se omite sin ROM).

## Límites

- **Sin prueba en consola** del disco con volumen «KOF XI». Es un campo de texto ISO9660 sin suma de comprobación, pero el BIOS inspecciona esa zona; si falla, `--keep-donor-volume`.
- Las plantillas (IP.BIN, `track01`, `track02`) son de un disco base de otro juego y contienen código de arranque de Sega. Construirlas sin él (por ejemplo con el IP del Katana SDK) está sin explorar.
- Solo KOF XI (`ax3201`) con las ROM originales; la comprobación por SHA-256 rechaza otras revisiones (por ejemplo la fmem1 «bilinear» de la comunidad).
- La conversión de megavolt se redistribuye como datos sin licencia conocida; ver NOTICE.md antes de publicar.
- No demuestra equivalencia ni cierra ningún paquete del plan maestro.
