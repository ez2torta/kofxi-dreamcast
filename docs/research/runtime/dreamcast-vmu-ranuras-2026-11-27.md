# Dreamcast: guardado en la VMU, ranuras y errores (27-nov-2026)

Responde a una prueba de tercero relatada por el usuario. **Cambios verificados solo en el PC; sin probar en consola ni en Flycast.**

## 1. Reporte (build, medio y modelo de VMU no anotados)
- El guardado funciona. Esto actualiza el «no funciona» del informe del 23-nov §5.
- Con un arcade stick (sin ranura de VMU) sale `VMU SAVE FAILED (-1)`.
- `VMU SAVE FAILED (-7)` es falta de espacio (coincide con `vmufs_write` de KOS).
- Funciona con VMU en A1; con VMU solo en A2 sale `-1`.
- No se sabe si las VMU se movieron o el mando se cambió con el menú abierto, ni si había otra VMU conectada.

## 2. Análisis (lectura de KOS `705c8629`)
- `-1` sale de `vmufs_setup`: el dispositivo no es válido o no se puede leer el bloque raíz, el directorio o la FAT.
- El loader guardaba un puntero a la VMU elegida al abrir el menú y no volvía a buscarla. KOS no libera la estructura al desconectar
  (`maple_driver_detach` solo la marca inválida) y `vmufs_setup` no mira esa marca: escribir en una ranura vaciada da `-1`.
  Esto explica el error al pasar de A1 a A2, o al cambiar a un stick, **con el menú abierto**.
- **No explicado:** un arranque en frío con la VMU solo en A2. Según el código, `maple_enum_type` la enumera igual que A1. Si el reporte era
  ese caso, la causa es otra; el mensaje nuevo dice qué ranura falla.

## 3. Cambios (`dreamcast/loader/vmu_io.h`, antes en `main.c`)
- Sin puntero guardado: las VMU se enumeran en cada carga y guardado.
- Orden al guardar: ranura usada antes, otra con el archivo, resto; ante VMU llena o fallo se prueba la siguiente. Puede acabar en la VMU de
  otro puerto: el mensaje dice cuál.
- Mensajes con ranura; `VMU FULL: NOT SAVED` reemplaza al `-7`.
- Sin cambios respecto de lo leído (o de los valores por defecto) no se escribe. Antes, sin archivo, START creaba uno o daba error; ahora un
  stick sin VMU no muestra error y una VMU conectada tarde no se pisa con los valores por defecto.
- Un fallo al pulsar START se muestra 2,5 s (antes la pantalla se borraba de inmediato).
- No hecho: leer una VMU conectada después de abrir el menú; selector manual de VMU.

## 4. Verificación en el PC
- `make dc-test` (con el entorno de KOS): código 0, incluido `test_vmu.c` (VMU simuladas; no prueba Maple ni la tarjeta real).
  Omitidas 5 pruebas de `test_apply_qr.py` por archivos locales ausentes y 1 en otra suite.
- Disco: `build/gdi-kofxi-arrange24-vmu` (receta del [informe de música](dreamcast-musica-arrange-24k-2026-11-27.md) con otro `--out`);
  `verify_music_gdi.py`: 230 lecturas correctas. SHA-256: `track03.iso` `7127ce0e…12d5`, `track04.iso` `e627a1b4…7471`.

## 5. Prueba pedida en consola (anotar el texto de la pantalla)
1. Arranque en frío con VMU solo en A2: cambiar un layout y salir con START; apagar, volver a entrar y ver `LOADED FROM VMU A2`.
2. Stick sin ninguna VMU: START sin cambios no debe avisar; con cambios debe decir `NO VMU: NOT SAVED`.
3. VMU en A1 al abrir, moverla a A2 y guardar: `SAVED TO VMU A2`.
4. A1 llena y otra VMU libre: guarda en la libre. Solo una llena: `VMU FULL: NOT SAVED`.
