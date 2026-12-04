# Cheats en el menú del loader Dreamcast (2026-11-22, sin probar en juego)

El usuario pidió elegir cheats en el menú inicial, activables y desactivables, para ver cómo andan.

## Qué hay (tecla Y en el menú principal)

| Cheat | Escritura por frame | Evidencia previa |
|---|---|---|
| TIME STOP | `0x8C35AB38` = `0x10` (flag de debug) | congela el reloj de ronda, probado en el host (unlock-bosses) |
| SAME CHARS | `0x8C35AB40` bit `0x80` (PS SAME) | probado en el host |
| ALL BOSSES | `0x8C35AB40` bits `0x7F` (PS GAI..MAGAKI) | probado en el host (ids 33..39) |
| LEADER CMD | `0x8C35AB3C` = `0x20000000` (L CMD FREE) | probado en el host |
| P1/P2 INF LIFE | vida de los 3 slots del equipo = 112 (`team+0x154+k*0x20`) | escritura medida en headless; se rellenan los 3 slots, no solo el activo |
| P1/P2 INF SUPER | `team+0x88` = `0xE0` (`0x8C27CBDC`, `0x8C27CDD4`) | escritura medida en headless (menús extra) |
| P1/P2 INF TAG | `team+0x8C` = `0xE0` | ídem |

Descartados: las demás banderas de debug (MUTEKI, No Life, Death, Undead, Time Down/Over, P Max, S Max…) dieron «sin diferencia» en el host.
Al principio omití la vida infinita porque el usuario no la había listado; la pidió después y se añadió (10 cheats, 13 de 13 registros con todos activos).

## Mecanismo

Los cheats usan el mismo gancho de entrada que los layouts (`0x8C021190`), que corre varias veces por frame; las escrituras son idempotentes.

- **Sin cheats activos el stub es byte a byte el que el usuario ya validó** (pruebas lo comprueban contra HEAD).
- Con cheats se carga una variante: limita el puerto a 0..1 (los puertos C y D usan las tablas de A y B; el juego es de 2 jugadores) y encadena a una rutina
  en `0x8C03E5E0`, que recorre registros `(dirección|tipo, valor u32)` y escribe 16 o 32 bits. Reutiliza el lugar de las tablas de los puertos 2 y 3.
- Todo dentro del relleno de ceros ya usado (`0x8C03E560..0x8C03E676`); capacidad 13 registros, el máximo real es 7.
- Los cheats arrancan siempre apagados y **no se guardan** en la VMU.
- Fuente de verdad: `dreamcast/button-layer/layer.py` (`CHEATS`, `build_cheat_routine`); `gen_layer_header.py` genera los datos del loader.

## Verificación (host)

- `test_layer.py`: la rutina real se ejecuta en el intérprete SH-4; cada cheat escribe exactamente sus bytes y nada más; la escritura de 16 bits no toca vecinos;
  valor de 32 bits completo; el remapeo de botones y r2 no cambian con cheats; sin cheats = stub validado.
- `test_builder.py`: 512 combinaciones máscara × presets; la imagen parcheada por C es idéntica a la de `layer.py`.
- Sobre el juego Mad Gear + rematch v11 con todos los cheats: 170 bytes cambian, todos en el gancho o el relleno.

## Qué no está demostrado

- **Confirmado por el usuario (2026-11-22, sin plataforma ni capturas):** LEADER CMD, SAME CHARS, super y tag funcionan. TIME STOP, ALL BOSSES y vida infinita: sin confirmar.
- Ningún otro cheat se ha probado jugando en Dreamcast ni en emulador. Las pruebas demuestran que los bytes y la rutina son correctos, no el efecto en pelea.
- Los efectos de las banderas se midieron en el recomp del host con el binario Atomiswave; el GDI comparte el código, pero no se midió allí.
- Prueba headless con el recomp: el recomp es una recompilación estática del binario Atomiswave y la rutina vive en una zona que no se recompila; haría falta el intérprete de
  desarrollo y comprobar que el recomp llama a la función de entrada `0x8C021170` con la misma estructura. No se intentó (requiere compilar el recomp en Docker).
- Posibles interacciones (por ejemplo SAME CHARS con el rematch) no se han estudiado.
