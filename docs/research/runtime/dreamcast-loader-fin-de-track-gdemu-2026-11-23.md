# Loader Dreamcast: por qué no arrancaba en consola real (fin de track, GDEMU) y por qué el gancho no llegaba a la RAM — 2026-11-23

Plan: [button-config Dreamcast](../../plans/plan-button-config-dreamcast.md). Código: [`dreamcast/loader/`](../../../dreamcast/loader/README.md).
Informe previo del loader: [2026-11-22](dreamcast-button-config-loader-2026-11-22.md) (decía «no probado en hardware»).

## Resumen

Dos problemas distintos, encontrados en este orden:

1. **El loader no arrancaba** (secciones siguientes): lectura de los últimos sectores del track.
2. **Con el loader arrancando, ni la capa de botones ni los cheats hacían efecto** (sección «Segundo problema»): las dos
   palabras del gancho no llegaban a la RAM del juego. Se corrigió escribiendo el parche por el alias sin caché.
3. **El jugador 2 no recibía su layout** (sección «Tercer problema»): el stub trataba `r6` como número de puerto y el juego
   le pasa el hueco de dispositivo (0, 6, 12, 18). Corregido en el stub; **confirmado en consola** con P1 NEOGEO-CD y P2 CHILE.

### Primer problema

El GDI con el loader funcionaba en Flycast pero en la consola real (GDEMU) quedaba en negro tras `LOADING...`.
**Causa hallada:** leer los últimos sectores del `track04` devuelve datos basura **sin dar error**. Como el juego era
lo último del track, su cola llegaba corrupta. **Corrección:** `make_gdi.py` añade
64 sectores de ceros detrás del juego y el loader lee 640 sectores (582 del juego + relleno). Con eso `gdi-fix-nomenu`
carga y permite jugar un crédito en la consola.

## Síntoma y punto de partida

- GDI «base-capa» (original con la capa de botones, sin loader): funciona en la consola.
- Loader con menú, y también `LOADER_MENU=0`: pantalla negra tras `LOADING...`. Flycast los ejecuta bien.
- Los GDI de los tres commits del loader (`c8857603`, `9bfe4616`, `e5bb5ce2`) se reconstruyeron para bisectar; el
  de `9bfe4616` es byte a byte el GDI «viejo» de `build/dc-loader-gdi/`. Todos los builds con loader fallaban, así que
  no era una regresión de un commit concreto sino algo común: arrancar KOS, leer, saltar.

## Método: etapas y comprobaciones

`LOADER_STAGE=1..3` (se queda en esa etapa y pinta la pantalla; ver README del loader). Todo en consola, `LOADER_MENU=0`:

| Etapa | Resultado |
|---|---|
| 1: KOS arranca | OK (pantalla azul) |
| 2: el GD leyó el juego y los primeros 16 B coinciden | OK (verde) |
| 3: capa aplicada en RAM | OK (verde) |
| 4: flujo completo + apagar DMA de maple, máscaras ASIC, timers y ARM del AICA antes del salto (`quiet`) | sigue en negro |

Con eso se descartó arrancar KOS y la lectura inicial, y que el estado que KOS deja al hardware fuera la causa
(`quiet` no lo arregló). Quedaba el handoff o los datos copiados.

## Diagnóstico del handoff: sumas por bloque

Se creó un stub que, en vez de saltar al juego, hace el handoff real y luego, **ya con el juego copiado a
`0x8C010000`**, suma cada bloque de 64 KB leyéndolo por la caché (P1) y sin caché (P2), lo compara con la suma
esperada y pinta una franja por bloque (verde/rojo) más números en hex. Se conserva como parche opcional:
[`diag-stage4-sumas.patch`](../../../dreamcast/loader/diag-stage4-sumas.patch) + [`gen_diag_truth.py`](../../../dreamcast/loader/gen_diag_truth.py).

Pistas, en orden, y qué se aprendió de cada una:

1. **Franjas verdes salvo el último bloque.** Copia y caché estaban bien; algo pasaba solo en la cola.
2. **Error mío en el diagnóstico (no una pista del hardware).** Los dígitos del stub no salían: el compilador convirtió
   un `switch` en una tabla en `.rodata` (`_CSWTCH`), que cae en la región donde el handoff escribe el juego, así que el
   stub leía basura. Regla: un stub que corre después del handoff no puede usar `.rodata`, saltos indirectos ni llamadas.
3. **Los números mostraron que el último bloque no contenía los datos del disco.** La suma esperada la calculaba el
   propio loader a partir de lo leído (comprobaba consistencia, no verdad). Se pasó a comparar contra las sumas reales
   del disco original, calculadas en el PC (`C5D93052` para el último bloque). En consola el último bloque daba valores
   distintos en cada ejecución (`B8FDD4B9`, `73B3F896`, …): RAM sin escribir, no datos del disco.
4. **El último bloque empieza justo en el sector 576 de la lectura**, es decir, en la última llamada. Se probó leer de
   distintas formas, siempre contra la suma real:

| Variante | Última franja |
|---|---|
| lotes de 64 sectores (actual) | **2 franjas rojas al final** |
| lotes de 6 sectores (todos del mismo tamaño) | 2 rojas |
| 1 sector por llamada | 2 rojas |
| 64 sectores de relleno tras el juego, leyendo 640 | **todo verde** |

Que el tamaño del lote no influya y que el relleno lo arregle apunta a leer cerca del final del track, no al tamaño de
la lectura.

## Corrección y verificación

- `make_gdi.py --pad-sectors` (por defecto 64): `track04.iso` pasa de 1,716,224 a 1,847,296 B. LBA del juego y `.gdi` no cambian.
- `main.c`: `GAME_READ_SECTORS = 640`. El código por lo demás es el mismo; el `track04` del loader limpio es idéntico al
  de `gdi-fix-menu`.
- **Confirmado en consola (GDEMU): `gdi-fix-nomenu` muestra `LOADING...`, arranca el juego y se juega un crédito.**
- `gdi-fix-menu` (con menú, VMU y cheats): ver «Límites».

## Por qué Flycast no lo mostraba

Flycast sirve el GD desde el archivo y no tiene el problema de fin de track. Tampoco emula la caché del SH-4, así que
este tipo de fallos no se ve ahí. Un PASS en Flycast no demuestra que el loader arranque en hardware.

## Segundo problema: el gancho no llegaba a la RAM (layouts y cheats sin efecto)

Con el loader ya arrancando, el usuario vio que los cheats no actuaban y los layouts no se aplicaban bien. Ambos dependen del
mismo gancho en la función de entrada del juego (`0x8C021170`). Se comprobó con el diagnóstico de sumas (etapa 4), ahora con
el menú activo (JAPAN/JAPAN, sin cheats) y la imagen esperada ya parcheada, calculada en el PC con `layer.py`:

- El bloque del gancho (franja 2) salía rojo y el del stub y las tablas (franja 3) verde. `apply_layer` devolvía 0.
- Filas hexadecimales: el gancho estaba **sin parchear** tanto en el origen como en el destino (`201BD111`, `84232F02` y
  `FFFF0000`, los valores originales). El stub y las tablas sí habían llegado.
- Sacar la VMU no cambió nada (se descartó una selección guardada que dejara las tablas en cero).
- Antes se había descartado que fuera la asignación de BUTTON SETTINGS: el usuario midió la asignación de fábrica (X=LP,
  Y=HP, A=LK, B=HK, C=E, L y R en E, Z sin función en stick) y coincide con `FUNC_OUT`.
- Se confirmó estáticamente que el stub lee el puerto en `@(8,r15)` (la función lo guarda ahí al entrar) y que quien la
  llama le pasa el índice de puerto en `r6`.

**Corrección:** `main.c` vacía toda la caché (`dcache_purge_all`) y aplica `apply_layer` sobre el alias sin caché (P2) del
staging, en vez de por P1. **Confirmado en consola (`gdi-fix-p2`, con menú):** los cheats actúan y el jugador 1 recibe su layout. La mezcla JAPAN+CHILE
que pareció funcionar **no validaba al jugador 2** (ver el tercer problema: sin remapeo, P2 se comporta como JAPAN).

**Lo que no se explicó:** por qué solo las dos palabras del gancho se perdían y no el stub ni las tablas, escritos con el
mismo `memcpy`. La hipótesis es una línea de caché sucia no escrita a la RAM, pero no se verificó. El GDI
`gdi-diag-parche3` (que lee el literal justo tras aplicar) se armó y no se llegó a probar, porque el arreglo ya funcionaba.

## Tercer problema: el jugador 2 usaba una tabla fuera de rango

Con `gdi-fix-p2`, el usuario probó P1 NEOGEO-CD y P2 CHILE: P2 se comportaba como JAPAN (es decir, como de fábrica). Antes, con
cheats activos, había visto a los dos jugadores con el mismo layout.

**Causa (estática, desensamblado del bucle que llama al parser):**
- El bucle recorre 24 huecos de dispositivo (4 puertos x 6 unidades), contador en `@(20,r15)`, y llama a la rutina `0x8C0FC374`
  con `r1 = i`, `r0 = 6`. Esa rutina es una división con signo que devuelve el **resto** (`mov r3,r0` al final); el parser solo
  corre si `i % 6 == 0`. Por eso `r6` vale 0, 6, 12 o 18 (puerto A, B, C, D) y no 0 a 3.
- El stub multiplicaba `r6` por 32 para elegir la tabla: P1 (`r6=0`) usaba la tabla 0, P2 (`r6=6`) leía a 192 bytes de las
  tablas, fuera de ellas, en relleno de ceros (sin remapeo) y datos del juego. Con cheats, el `& 1` del índice daba 0 para P2, así
  que usaba la tabla de P1. Los dos síntomas observados encajan.
- Los tests de `layer.py` pasaban el puerto como 0 a 3 directo en `@(8,r15)`, así que no podían detectarlo. El supuesto «r6 es el
  puerto» venía del informe de factibilidad y no se había comprobado contra el bucle.

**Corrección:** `índice = (r6 & 2) * 16`: da offset 0 (puertos A y C) o 32 (B y D), es decir, las tablas 0 y 1. El código es el mismo con
y sin cheats y cabe en los mismos 64 bytes. Los puertos C y D usan los layouts de A y B. Los tests ahora pasan `puerto * 6` y hay una
prueba de regresión (P1 NEOGEO-CD / P2 CHILE) que falla con el stub antiguo y pasa con el nuevo. Pruebas del host: 17 en `test_layer.py`, y
el parche del loader (C) coincide con `layer.py` en 65536 valores por layout y en 3072 combinaciones de layouts y cheats.

**Confirmado en consola (GDI `gdi-fix-slot`):** con P1 NEOGEO-CD y P2 CHILE cada jugador recibe su layout. Otras combinaciones siguen en prueba
por el usuario; no hay un registro de cuáles.

## Límites (no demostrado)

- No se sabe **quién** devuelve la basura: el GDEMU, su firmware o la tarjeta SD. No se probó en otro GDEMU, en un
  GD-ROM real ni en otros emuladores.
- No se determinó cuántos sectores del final fallan. Las franjas son de 64 KB (32 sectores) y salían mal las dos
  últimas: al menos 2 sectores malos (uno por franja) y como mucho 38 (desde el sector 544).
- No se probó si basta con el relleno en disco **sin** leerlo, ni un relleno menor de 64 sectores.
- Pistas sin explicar: en una ejecución del diagnóstico la lectura por caché del último bloque difería de la lectura
  sin caché en una palabra (`74B3F896` frente a `73B3F896`). No se investigó; con la corrección ese bloque coincide.
  Tampoco se probó la variante sin reset de PVR/ASIC (`NOPVR`), que no hizo falta.
- Con `gdi-fix-slot`: P1 NEOGEO-CD y P2 CHILE funcionan según el usuario, y con `gdi-fix-p2` los cheats. **MEXICO queda mal en el mando**, que no tiene C
  ni Z (falta HP), y no se ha probado el resto de combinaciones. La VMU y la persistencia no tienen validación propia.
- Los GDI Mad Gear (`kofxi_madgear_gdi` + rematch v11) no se probaron en ningún entorno.
- Esto no es evidencia de equivalencia ni cierra ninguna fase del plan maestro.

## Reproducir

```sh
source tools/kos/environ.sh
make -C dreamcast/loader clean all
python3 -I dreamcast/loader/make_gdi.py --src "<carpeta GDI con capa>" --unpatch-layer --out build/gdi-fix-menu
# diagnóstico de sumas (opcional):
patch -p1 < dreamcast/loader/diag-stage4-sumas.patch
python3 -I dreamcast/loader/gen_diag_truth.py "<carpeta GDI con capa>" dreamcast/loader/diag_truth.h
LOADER_MENU=0 LOADER_STAGE=4 make -C dreamcast/loader clean all   # y make_gdi.py como arriba
# para comprobar el parche con el menú activo: python3 -I dreamcast/loader/gen_diag_truth.py "<carpeta>" dreamcast/loader/diag_truth.h japan japan 0
#   y construir sin LOADER_MENU=0; el stub muestra el valor devuelto por apply_layer y palabras clave del gancho
patch -R -p1 < dreamcast/loader/diag-stage4-sumas.patch            # revertir
```
