# Layouts predefinidos del menú de botones (2026-11-22)

Plan: [plan-button-config-dreamcast](../../plans/plan-button-config-dreamcast.md). Loader: [`dreamcast/loader/`](../../../dreamcast/loader/README.md).
Origen: los pasó el usuario en el chat el 2026-11-22 para reemplazar los predefinidos de prueba. Los nombres y
asignaciones son suyos; aquí solo se registran y se comprueban.

## Tabla

Botones de la palabra Maple del DC. A, B, X, Y existen en mando y stick; C y Z solo en stick arcade.
Funciones: LP, HP, LK, HK, E (blowback), NONE. Los gatillos siguen en E (el port) y no entran en esta tabla.

| Nombre | A | B | X | Y | C | Z |
|---|---|---|---|---|---|---|
| JAPAN | LK | HK | LP | HP | E | E |
| CHILE | HP | HK | LP | LK | E | E |
| NEOGEO-CD | LP | LK | HP | HK | E | E |
| MEXICO (23-nov) | HK | E | LP | LK | HK | HP |
| EXPERIMENTAL | LP | E | LK | HP | E | HK |

## Comprobaciones (host, sin ejecutar el juego)

- Los cuatro usan 6 pares botón → función; es el máximo de las tablas de `layer.py` (`N_PAIRS = 6`), así que caben.
- Todos los nombres de función son válidos y cada layout alcanza LP, HP, LK, HK y E.
- JAPAN coincide con PORT (X=LP, Y=HP, A=LK, B=HK, C=E) más Z=E. No es un layout nuevo: es PORT con Z útil en stick.
- EXPERIMENTAL tiene **dos** botones en E (B y C) y un mando sin C ni Z pierde HK: en mando estándar (sin Z) este
  layout no tiene HK, solo `A=LP`, `B=E`, `X=LK`, `Y=HP`. Es intencionado o no, lo decide su autor; se anota por si es un olvido.
- NEOGEO-CD y CHILE usan los cuatro botones de cara del mando para LP/HP/LK/HK (con E en los gatillos).

## Estado

Decisión del usuario (2026-11-22): los predefinidos de prueba (PORT, ALT, STICK, STICK ALT) se reemplazan y **JAPAN es el
defecto**.

- **En el loader:** JAPAN, CHILE, NEOGEO-CD y MEXICO, en ese orden (`layer.py` `LAYOUTS`, `gen_layer_header.py` `NAMES`), más 2 slots CUSTOM.
- **EXPERIMENTAL: pospuesto.** El usuario lo quiere con un gatillo que repita una función (HK), para que el mando sin Z no pierda
  HK. Eso exige remapear los gatillos por jugador y hoy no se puede: los gatillos usan literales compartidos por ambos
  puertos, tras el gancho actual (análisis en el [informe del loader](dreamcast-button-config-loader-2026-11-22.md)).
  Requiere un segundo gancho en `0x8C021272`. Hasta entonces EXPERIMENTAL no está en el menú.
- Con `LOADER_MENU=0` no se aplica ninguna capa (ni siquiera JAPAN): el GDI queda sin diferencias de datos frente al original.

Comprobado en el host: para las 9 combinaciones P1×P2 de los tres layouts, el `track04` parcheado por el loader (C) es
idéntico byte a byte al de `layer.apply` (Python); el constructor de tablas CUSTOM coincide con el modelo en 17 layouts.
No se probaron en emulador ni hardware.

## MEXICO (2026-11-23)

Pedido por el usuario: «MEXICO es LP LK HP / HK E HK», con la disposición física del stick (arriba X Y Z, abajo A B C):
X=LP, Y=LK, Z=HP, A=HK, B=E, C=HK. Usa 6 pares (el máximo) y alcanza LP, HP, LK, HK y E. Tiene HK en dos botones (A y C).
En un mando sin C ni Z solo quedan X=LP, Y=LK, A=HK y B=E, así que **falta HP**: en mando estándar este layout no tiene HP
(los gatillos siguen en E). Se anota por si no es lo que se quería.

Se añadió al final de la lista (JAPAN sigue de defecto). Como cambia el número de predefinidos, un `KOFXILAYOUT` guardado
con 3 se descarta entero al arrancar y vuelve a los defectos (es el comportamiento previsto del formato, ver `layout_store.h`).
Comprobado en el host: tests de `layer.py` y del formato de VMU; el `track04` que parchea el loader (C) es idéntico al de
`layer.apply` para las combinaciones de predefinidos × máscaras de cheats, incluida MEXICO; la vista previa del menú lo muestra
dentro de pantalla. No probado en emulador ni consola.

**Resultado en consola (23-nov, `gdi-fix-p2`):** el jugador 1 recibe su layout; el jugador 2 no (se corrigió en el stub después y **se confirmó en consola** con P1 NEOGEO-CD y P2 CHILE: ver el informe del loader). MEXICO queda mal en el mando, como se anotó (falta HP). Idea del usuario: que L y R del mando actúen como Z y C, para que un layout pensado para stick valga igual en mando.
Hoy L y R dan E para ambos jugadores (literales del juego compartidos) y el gancho corre antes que ese código.


## Gatillos (2026-11-23)

L actúa como Z y R como C antes del layout (ver [informe](dreamcast-gatillos-z-c-2026-11-23.md); probado solo en el host). Con eso MEXICO queda completo en el mando: L = HP (Z) y R = HK (C). Si un layout no tiene Z, L sigue siendo E.
