# Dreamcast: arrange a 24 kHz y menú ARCADE/ARRANGE (27-nov-2026)

Implementa la decisión del [plan de música](../../plans/plan-musica-dreamcast.md) tras los hipos en consola. Reemplaza las tres opciones del
[informe del 24-nov](dreamcast-musica-ps2-zona-virtual-2026-11-24.md). **Verificado solo en el PC.**

## 1. Formato del arcade
Cabeceras de los 359 ADX del filesystem G1ROM: 301 a 18 kHz mono, 57 a 24 kHz estéreo y 1 a 44,1 kHz mono (`ADX0161`, 2,1 s, sin
mapear). **Las 37 pistas de música del mapa son 24 kHz estéreo.** En las 28 del alcance, el loop (sí/no) coincide entre arcade y arrange.

## 2. Cambios
- `audio_swap.adx_resample`: decodifica y remuestrea con ffmpeg (48 → 24 kHz, filtro de 64, corte 0,97) y codifica con `adx_encode`, un
  codificador propio. Cabecera v3 con los puntos de loop divididos por dos, inicio alineado a bloque (relleno de hasta 31 muestras de
  silencio) y byte de inicio alineado a sector.
- `music_pack.py`: 28 pistas (fuera los Endings 1–9; dentro Staff Roll y Continue Service), dos ventanas (arcade y arrange); falla si el
  arrange no queda en el mismo formato y con el mismo tipo de loop que el arcade.
- Loader: `ARCADE` / `ARRANGE`; `apply_intro` acepta `sel` 0 o 1. El driver no cambió.

### Codificador
El codificador ADX de ffmpeg no escribe loops y, según se observó al leer el resultado, daba errores grandes en pasajes fuertes (27 muestras
con error > 8000 en `ADX0150`). `adx_encode` codifica en lazo cerrado con la saturación a 16 bits del decodificador, usa multiplicador =
valor guardado + 1 ([vgmstream](https://github.com/vgmstream/vgmstream/blob/master/src/coding/adx_decoder.c); ffmpeg no suma el 1, y en
tres pistas medidas la diferencia fue ≤ 0,1 dB) y limita el valor guardado a `0x0FFF`, el máximo observado en las 37 pistas arcade y en
las 37 arrange de PS2.

**Compromiso medido** (error contra el PCM remuestreado):

| Pista | Tope de multiplicador | SNR | Muestras con error > 8000 |
|---|---|---|---|
| `ADX0150` | 0x1000 (**elegido**) | 21,8 dB | 896 |
| `ADX0150` | 0x1000, volumen −3 dB | 23,2 dB | 63 |
| `ADX0150` | 0x1FFF (con el valor guardado sin restar 1) | 23,5 dB | 6 |

Se eligió quedarse en el rango de los archivos originales y no tocar el volumen: no se localizó el decodificador del juego, así que no se
comprobó que acepte valores mayores. La música arcade también llega a ese tope (en tres pistas, entre 0,5 % y 3 % de los bloques). Si al
oído hay chasquidos, las alternativas son las de la tabla. El arrange ya suena entre 1,6 y 6,4 dB (RMS, mediana 4,1) más bajo que el
arcade.

## 3. Resultados
- Paquete: 28 pistas, 68,5 MB, ventana de 69,0 MB, ninguna fuera. `track03.iso`: 380.301.312 B (antes 733.784.064).
- Costo por segundo de música igual al del arcade (24 kHz estéreo).
- `verify_music_gdi.py`: 230 lecturas correctas, con formato y loop del arrange iguales a los del arcade.
- `make dc-test`: código de salida 0; `test_music_pack.py` 16 pruebas.

## 4. Receta
```
python3 -I dreamcast/gdi-from-rom/music_pack.py build --roms roms --afs build/musica-mapeo/work/KOFXIBGM.AFS \
    --map dreamcast/audio-mapeo/mapa-musica.csv --out build/music-pack-24k
python3 -I dreamcast/gdi-from-rom/build_all.py --roms roms --out build/gdi-kofxi-arrange24 --driver own --music-pack build/music-pack-24k
source tools/kos/environ.sh && python3 -I dreamcast/gdi-from-rom/verify_music_gdi.py --gdi build/gdi-kofxi-arrange24 --pack build/music-pack-24k
```
SHA-256 de `build/gdi-kofxi-arrange24`: `track03.iso` `93be0325…26d2`, `track04.iso` `01ccdbfd…f33f`.

## 5. Límites
- Sin probar en Flycast ni en consola; la causa de los hipos sigue sin identificar. En este build ARCADE se sigue leyendo de la ventana al
  final del track03 (hipótesis H2 y H3 del plan).
- Nadie ha escuchado todavía el arrange reducido ni sus loops. Es una segunda compresión.
