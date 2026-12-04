# Plan: música alternativa en el port de Dreamcast

**Fecha:** 2026-11-27. **Estado:** alcance reducido **implementado y verificado solo en el PC**
([informe](../research/runtime/dreamcast-musica-arrange-24k-2026-11-27.md)); faltan Flycast y consola. La versión de 31 pistas (24-nov) tuvo problemas en
consola real según una prueba de un tercero. Subordinado al plan maestro (frente lateral Dreamcast). Solo
con el [driver propio](plan-driver-gdrom-propio-dreamcast.md).

## 1. Qué pasó en consola

Relato del usuario sobre la prueba de un tercero en una Dreamcast real: la prueba salió mal y **en partes de la pelea la consola tuvo
hipos**. El build de 31 pistas tampoco se había probado en Flycast antes de enviarlo.

**No se sabe** (preguntar antes de sacar conclusiones): qué GDI exacto se probó (se supone `gdi-kofxi-music`), con qué medio (GDEMU u
otro), qué opción estaba elegida (ARCADE, PS2 o PS2 ARRANGE), si hubo otros fallos además de los hipos y si Mad Gear o los cheats estaban
activos.

## 2. Hipótesis (ninguna confirmada)

| # | Hipótesis | Lo que sí se sabe | Cómo se descarta |
|---|---|---|---|
| H1 | El audio de 48 kHz cuesta demasiado | Las 37 pistas arcade son 24 kHz estéreo y las 37 arrange son 48 kHz estéreo: el doble de bytes por segundo y de muestras | Hipos con PS2/ARRANGE y no con ARCADE en el mismo build |
| H2 | La disposición en disco | En el build de 31 pistas, también ARCADE se lee de una ventana al final de un track03 de 734 MB (el original mide 235 MB) | Hipos con ARCADE en ese build y no en `gdi-kofxi-test-own`; el efecto esperable depende del medio |
| H3 | La zona virtual o la redirección | Verificada solo en el banco SH-4; nunca en emulador ni consola | Probar el build en Flycast; comparar contra `gdi-kofxi-test-own` |
| H4 | Algo ajeno a la música (driver propio, Mad Gear, otro) | El driver propio había funcionado en consola, sin que se mirara específicamente si había hipos | Hipos también en `gdi-kofxi-test-own` |

## 3. Decisión (27-nov, del usuario)

1. El menú ofrece solo **ARCADE / ARRANGE** (se quita la opción PS2 normal).
2. Entran las pistas con certeza: **todas menos los endings**. Son **28**: las 37 menos Endings 1 a 9 (`ADX0155`–`ADX015D`). El **Staff
   Roll** (`ADX015E`) entra con el arrange, por ahora (confirmado por el usuario); Continue Service (`ADX0166`) también entra.
3. El arrange se **reduce de formato** para no pedirle a la consola más que el original: **24 kHz estéreo**, igual que el arcade.
4. **Mono** queda de reserva: solo si hay hipos con 24 kHz estéreo y no con ARCADE. A 24 kHz estéreo el costo de lectura y de muestras
   ya es el mismo que el del arcade; mono pierde calidad.

## 4. Trabajo (hecho el 27-nov; las cifras medidas están en el informe)

1. **Reducir el arrange** (`music_pack.py`): decodificar a 48 kHz, remuestrear a 24 kHz y codificar ADX v3. El codificador de ffmpeg no
   escribe loops: la cabecera la arma el repo, con el inicio y el fin del loop llevados a 24 kHz, el inicio alineado a bloque (32 muestras)
   y su byte alineado a sector (`0x800`, como en los ADX arcade). Es una segunda compresión: hay que escucharla.
2. **Disco:** dos ventanas (arcade y arrange) en lugar de tres. Cada pista mide el mayor de las dos versiones.

   | Formato del arrange | Suma de las 28 pistas | Exceso sobre el tamaño arcade |
   |---|---|---|
   | 24 kHz estéreo | 68,5 MB | 11,7 MB |
   | 24 kHz mono | 56,8 MB | 0 (ninguna pista supera a la arcade) |

   Cifras estimadas desde las cabeceras ADX. Con estéreo las pistas no caben en su sitio y siguen en la zona virtual: la suma supera
   los 63,98 MB del banco 2, así que usa también el banco 3 (ya implementado). El track03 bajaría de 734 MB a unos 380 MB (estimado).
   Si las pruebas apuntan a H2 o H3, revisar una disposición que no mueva los records ni el arcade (solo trivial en mono; exige redirigir
   varios rangos o una copia sombra del rango).
3. **Menú y loader:** `sel` 0 o 1; rechazar el 2.
4. **Herramientas y pruebas:** `verify_music_gdi.py` con dos selecciones; comprobar que cada arrange queda en 24 kHz estéreo, con loop
   coherente; ampliar `test_music_pack.py`.

## 5. Pruebas de control

Se pueden hacer ya, con builds existentes y antes de cambiar código. Misma pelea (mismos equipos y escenario) en cada caso, sin Mad Gear ni
cheats en la primera ronda.

| Caso | GDI | Opción | Separa |
|---|---|---|---|
| A | `gdi-kofxi-test-own` (sin música alternativa) | — | H4 |
| D | `gdi-kofxi-arrange24` (reducido, nuevo) | ARCADE y ARRANGE | aceptación (§6) |
| B | `gdi-kofxi-music` | ARCADE | H2, H3 |
| C | `gdi-kofxi-music` | PS2 ARRANGE | H1 |

## 6. Aceptación

- PC: pruebas y `verify_music_gdi.py` en verde.
- Flycast: una pelea completa en cada opción, con el loop de al menos un tema escuchado, **antes** de enviar el GDI a consola.
- Consola: la misma pelea en ARCADE y ARRANGE sin hipos. Si ARCADE también los tiene, la causa no es el formato del arrange y el lote no se
  cierra.

## 7. Bitácora

- **27-nov (2):** implementado: `build/gdi-kofxi-arrange24`, 28 pistas, arrange a 24 kHz estéreo, codificador ADX propio con el rango de
  escala de los originales; `make dc-test` y 230 lecturas correctas. Sin Flycast ni consola.
- **27-nov:** hipos en consola según un tercero; se acuerda ARCADE/ARRANGE, 28 pistas (con Staff Roll) y arrange a 24 kHz estéreo. Sin implementar.
- **24-nov:** 31 pistas, tres opciones, zona virtual; verificado solo en el PC ([informe](../research/runtime/dreamcast-musica-ps2-zona-virtual-2026-11-24.md)).
- **23/24-nov:** toggle de la intro; arreglo del offset relativo al record 3; PS2 y arrange de la intro suenan completas en Flycast
  ([informe](../research/runtime/dreamcast-audio-ps2-adx-intro-2026-11-23.md)).
