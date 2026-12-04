# Loader mínimo de button config: compilación y armado del GDI (2026-11-22)

Plan: [B2/B3](../../plans/plan-button-config-dreamcast.md). Toolchain: [B0](dreamcast-button-config-b0-toolchain-2026-11-22.md).
Código: [`dreamcast/loader/`](../../../dreamcast/loader/README.md).

## Qué se hizo

- Revisado senkosp (`loader/main.c`, `kit/loader/handoff.S`): staging en RAM alta + stub PIC relocado, sin
  escribir en el destino mientras el loader sigue vivo. Resuelve el choque de KOS (`0x8C010000`) con la carga del juego.
- Loader propio (`main.c`): menú de texto P1/P2 (PORT, ALT, STICK), lectura de 582 sectores en LBA 450128 (FAD 450278),
  parcheo en RAM (`apply_layer.h`), handoff. Compila con `kos-cc`: `build/1ST_READ.BIN` 209,268 B.
- `make_gdi.py`: track03 con el largo de `1ST_READ.BIN` cambiado (6 bytes, ambos endian); track04 = loader + juego.
- Carpeta de entrada: «KOF XI GDI - capa botones» (original + capa). Revertida su capa, el `track04.iso` da el
  SHA-256 original `93c36dae…c609`. La carpeta `kofxi_madgear_gdi` es el original más el parche Mad Gear.

## Resultados (medidos en el host)

| Comprobación | Resultado |
|---|---|
| `apply_layer` (C, host) sobre el original, P1 alt / P2 stick | idéntico byte a byte al `track04.iso` ya parcheado |
| PORT/PORT | sin cambios |
| Sobre un juego ya parcheado | rechaza (-1) y no escribe |
| GDI armado: loader al inicio de track04, relleno a 0, juego en el sector 128 con el SHA original | sí |
| `track03`: solo difieren los 6 bytes del largo | sí |

## Límites (no demostrado)

- Nada se ejecutó en emulador ni hardware. No se sabe si el juego arranca tras KOS, ni que `0x8C010000` sea
  la entrada (el primer opcode de `track04` es código, pero no se verificó contra la BIOS).
- Posibles diferencias de estado respecto al arranque directo del IP.BIN (RAM baja de la BIOS, GD, AICA, TA).
  senkosp resetea TA/PVR y deja la MMU apagada; aquí se copió ese bloque sin validarlo para KOF XI.
- El criterio de B3 («sin menú, sin diferencias frente al GDI original») queda pendiente de prueba del usuario.
- `Mad Gear` no se probó.

## Corrección tras la primera prueba del usuario (2026-11-22)

Con el primer GDI el menú salió, pero PORT/PORT reiniciaba la DC y con P1 cambiado salía «unexpected game
bytes». Causa: el loader leía con FAD = LBA del `.gdi` (450128), pero KOS lee por FAD = LBA + 150
(450278), así que leía 150 sectores antes del juego. Corregido (`GAME_LBA`, `GAME_FAD = LBA + 150`).
Además el loader comprueba los primeros 16 B del juego antes de saltar y, si no coinciden, se detiene con
pantalla roja y los bytes leídos. **La corrección no está probada en emulador:** es una causa inferida de
dos síntomas, no una medición.

## v2: layouts por jugador, editor y portada (2026-11-22)

Con el loader v1 funcionando (el usuario confirmó que arranca el juego), se amplió el menú:

- Por jugador: PORT, ALT, STICK y 4 slots CUSTOM compartidos. `A` sobre un CUSTOM abre el editor:
  A, B, X, Y, C y Z asignables a LP, HP, LK, HK, E, NONE o STOCK (sin cambio). `Y` resetea el slot.
  Aviso en pantalla si un jugador queda sin botón E.
- `TRIG` (global, ambos jugadores): E (port) u OFF. OFF cambia a `0xFFFFFFFF` los tres literales
  `0x8C0211E0`, `0x8C021248`, `0x8C021250`, que hoy valen `0xFFFFFFFE` (E).
- Portada recortada de la imagen del usuario (`assets/`, no se versiona), 224x224 en 256 colores.
  El loader mide 260,512 B; `track04` reserva ahora 256 sectores (juego en LBA 450256 = FAD 450406).

### Por qué los gatillos no son por jugador (análisis estático de `0x8C021170`)

El gancho de la capa va **antes** del procesado de los gatillos. Ese procesado usa literales de código
(compartidos por ambos puertos) y un estado con histéresis en `0x8C135152+puerto` (R) y `0x8C13516A+puerto` (L).
El gatillo de `resp+3` (R) fija bit 0 con `0x8C0211E0`/`0x8C021248`; el de `resp+2` (L) con `0x8C021250`.
El estado «L sostenido» de `0x8C02126A` usa `0xFFFFFEFF` (bit 8) y **no** está parcheado por el port: solo actúa en la
zona intermedia del gatillo analógico. No se cambió.
Hacerlos por jugador exige un segundo gancho tras ese bloque (`0x8C021272`) que lea esos estados; no está hecho.

### Pruebas (host)

| Comprobación | Resultado |
|---|---|
| `apply_layer` alt/stick sobre el original | idéntico al `track04` de referencia |
| gatillos OFF con presets PORT | cambian 67 bytes: gancho, stub, tablas y los 3 literales |
| `layer_build_table` (C) vs `layer.remap_raw` | 17 layouts, comportamiento idéntico en los 65536 valores de botones |
| `test_layer.py` (intérprete SH-4) | 9 pruebas OK, 1 omitida |

### Límites

- El menú nuevo **no se ha visto ni probado en emulador ni hardware**: solo compila. La disposición del texto
  (columna de 392 px) se calculó, no se miró en pantalla.
- Los slots CUSTOM no se guardan: se pierden al apagar (no hay VMU ni flash).
- No distingue mando de stick ni hot-swap (una tabla por puerto).
- La imagen es del usuario y no se versiona.

### v3: tras la prueba del usuario (2026-11-22)

El usuario confirmó que el menú y el editor CUSTOM funcionan en su prueba. Dijo que `TRIG` OFF «está de más» y que la
foto «no se ve bien» (sin detalle del defecto). Cambios:

- Se quitó `TRIG` y el aviso de «sin E» (con los gatillos siempre en E, todo jugador tiene E): `apply_layer` ya no toca
  los literales de gatillo.
- 4 layouts predefinidos: PORT, ALT, STICK y **STICK ALT** (propuesta mía: A B C = LP HP E; X Y Z = LK HK E). Son
  propuestas, no decisiones.
- 2 slots CUSTOM compartidos (cualquiera de los dos jugadores puede usar cualquiera).
- Portada en RGB565 directo (224x224, 100,352 B), sin paleta de 256 colores ni dithering. **La causa del defecto de la
  foto es una suposición** (granulado por cuantización); no se vio en pantalla.
- Loader de 310,092 B (de 524,288 reservados). GDI de prueba regenerado.

Pruebas de host: `apply_layer` alt/stick idéntico a la referencia; PORT/PORT sin cambios; STICK ALT + PORT cambia 78 bytes;
`test_builder.py` 17 layouts OK; `test_layer.py` 9 OK (1 omitida).

### v4 (2026-11-22)

Los predefinidos pasan a ser JAPAN (defecto), CHILE y NEOGEO-CD ([informe de layouts](dreamcast-button-layouts-2026-11-22.md)).
`LOADER_MENU=0` ahora no aplica ninguna capa. GDI de prueba con menú: `build/dc-loader-gdi/`; sin menú:
`build/dc-loader-gdi-nomenu/` (para el criterio de cierre de B3, aún sin probar por el usuario).

### Resultado de la prueba del usuario (2026-11-22)

El usuario reportó que el GDI con menú y el GDI sin menú «funcionaron todo bien», y que la portada se ve bien. Es un reporte
de una sola persona, sin plataforma especificada para esta última ronda (las anteriores fueron en emulador) y sin logs ni
capturas en el repositorio. No cubre hardware, hot-plug ni P2 con stick en consola. Por tanto B3 queda cumplido según el
usuario y B4 no se da por cerrado: sigue pendiente la prueba en hardware.

Peticiones abiertas del usuario: mostrar la configuración de P1 y P2 a la vez, en formato «cajita» con la disposición de
un stick (X Y Z arriba, A B C abajo); y EXPERIMENTAL (necesita gatillos por jugador). Input lag: aún sin medir.

### v5: cajitas P1/P2 a la vez (2026-11-22, sin probar)

A petición del usuario, el menú muestra a P1 y P2 a la vez en dos cajitas con la disposición de un stick arcade
(arriba X Y Z, abajo A B C; el mando solo tiene A B X Y) y la portada debajo a la izquierda. Cambian los controles:
izquierda/derecha elige jugador, arriba/abajo el layout, `A` edita un CUSTOM; el editor mueve un cursor por la cuadrícula
(`A` siguiente función, `X` anterior, `Y` reset, `B` volver). Se quitó la fila START GAME: arranca con START.

Comprobado en el host: el dibujo real (`menu_draw.h`) se renderiza con `preview_menu.py` en tres estados y ningún
rectángulo ni texto sale de 640x480; `test_builder.py` y `test_layer.py` siguen en verde; el loader compila sin
advertencias (310,000 B). **No se ha visto en pantalla real ni en emulador:** la fuente de la vista previa es una
aproximación. El GDI de prueba está regenerado en `build/dc-loader-gdi/`.

### v6: créditos, guardado en la VMU y base Mad Gear (2026-11-22, sin probar)

Peticiones del usuario tras ver las cajitas («quedó increíble»):

- **Créditos:** «by Tortita (ez2torta)» arriba a la derecha y `github.com/ez2torta` abajo. La licencia MIT de
  naomi-dc-port-kit exige conservar su aviso: `handoff.S` se enlaza por ruta y no se copia; se acredita en el README.
- **Guardado en la VMU:** archivo `KOFXILAYOUT` (23 bytes útiles; ver v7 para el tamaño real en disco) con los 2 CUSTOM y la elección de cada jugador (formato versionado
  con suma de comprobación). Se lee al abrir el menú y se escribe al salir del editor y al pulsar START, solo si cambió.
  Estado visible en pantalla: LOADED / SAVED / NO VMU / SAVE FAILED.
- **Mad Gear:** `make_gdi.py` acepta la carpeta `kofxi_madgear_gdi`; se armó `build/dc-loader-gdi-madgear/`
  (juego con SHA-256 `12cdc315…`, el de su README). El original sigue en `build/dc-loader-gdi/`.
- **Gatillos por jugador:** sigue a largo plazo (segundo gancho en `0x8C021272`); no se tocó.

**Qué versión de Mad Gear:** la única que hay para esta GDI sale de `kofxi mad gear.zip` (EPR Atomiswave, SHA-256
`5d2e2054…`, 14-nov). El nombre no trae número de versión y no se puede saber desde aquí si existe una más nueva. El «v1.2»
que hay en la máquina es de PS2 y no aplica.

Pruebas de host: `test_store` (ida y vuelta, cualquier bit alterado se rechaza, valores fuera de rango con checksum válido,
otra lista de predefinidos, cabe en 1 bloque); el parcheo del loader aplica sobre Mad Gear con los 3 casos de presets
(92 bytes cambiados); la vista previa sigue sin salirse de 640x480; compila sin advertencias (310,140 B).
**No probado:** lectura/escritura real de la VMU (ni emulador ni hardware), ni el arranque de Mad Gear con el loader.
Riesgo conocido: un VMU sin bloques libres da «SAVE FAILED» y el menú sigue funcionando; el archivo ocupa 1 bloque.

### v7: correcciones del guardado en la VMU (2026-11-22)

El usuario reportó que el guardado «no está grabando y/o leyendo». Revisando `vmufs.c` de KOS (`705c8629`) se encontraron dos
errores propios de v6 (el test de v6 los dejó pasar porque probaba el formato con un buffer de 23 B, no con lo que devuelve KOS):

1. **Lectura (causa segura del «no lee»):** `vmufs_read` devuelve el tamaño en bloques de 512 B (`filesize * 512`) y v6 exigía
   exactamente 23 B, así que rechazaba siempre un archivo válido. Ahora se acepta cualquier largo múltiplo de 512 (máx. 4096)
   y manda el checksum de los primeros 23 B.
2. **Escritura:** `vmufs_write` redondea a 512 B y copia 512 B desde el buffer entregado; v6 pasaba 23 B de la pila, así que el
   resto del bloque se escribía con basura de la pila (no era un fallo, pero sí un defecto). Ahora se pasa un bloque de 512 B
   rellenado con ceros. Un archivo escrito por v6 se sigue pudiendo leer (el relleno no cuenta en el checksum).

Además: espera de hasta 1,5 s a que aparezca la VMU si aún no hay ninguna (puede enumerarse tras el primer escaneo de Maple);
el código de error de `vmufs_write` se muestra en pantalla («VMU SAVE FAILED (-4)»); si el archivo existe pero es inválido sale
«SAVE FILE REJECTED».

Pruebas de host (`test_store.c`, reescrito): ida y vuelta por bloque de 512 B, 184 bits alterados rechazados sin tocar el
destino, relleno con basura aceptado, choice/función/versión/lista/slots inválidos con checksum correcto rechazados. Se
comprobó que el test **falla en 3 casos con el código de v6** (mutación) y pasa con el actual.

**Limitación:** el «no graba» no se ha reproducido ni diagnosticado: el error de lectura explica el «no lee», pero si además
no escribe, la causa aún no se conoce. La pantalla ahora distingue NO VMU / SAVED / SAVE FAILED (código) / SAVE FILE REJECTED;
ese texto es el dato que falta. No se ha probado nada contra una VMU real ni emulada.

### v8: rematch rápido de AW Multi sobre Mad Gear (2026-11-22, sin probar)

El usuario pidió que el parche de rematch rápido de AW Multi quede actualizado en la imagen Mad Gear. Al revisar `origin/ATG-02`
(solo lectura, sin merge) y la imagen: **la imagen Mad Gear ya traía el rematch en la versión v10**; de las 256 posiciones que toca
v11, 217 ya coincidían. v11 (ATG, `d3d334ca`) solo lee el pad del lado que se une; v10 combinaba ambos. El delta son 42 bytes,
el mismo «42 B» que cita ATG. Detalle, tabla de botones por layout y límites en
`dreamcast/madgear-qr/README.md`.

- `make_gdi.py --qr-v11` aplica el delta con comprobación previa; el GDI de prueba es `build/dc-loader-gdi-madgear/`
  (juego con SHA-256 `5b35d6a6…`). Difiere de Mad Gear en exactamente 42 bytes.
- Los combos son por función (LK = «A», LP = «B» del parche), así que dependen del layout elegido.
- Descartado como interpretación: un build para el cartucho AW Multi real. Haría falta `kofxi mad gear.zip`, que no está en esta
  máquina, y reconstruirlo desde el GDI deja 4 palabras sin confirmar.

Pruebas de host: 6 pruebas (`test_apply_qr.py`): delta sano, 42 bytes e idempotencia, base no Mad Gear y estado mixto abortan sin
escribir, no pisa el gancho ni el stub de la capa, y zonas idénticas al parche v11 de ATG. **No probado** en emulador ni hardware.

### Confirmación del usuario (2026-11-22)

Tras v5 a v8 el usuario escribió «si está todo perfecto» (cajitas, créditos, guardado en la VMU y rematch v11 sobre Mad Gear) y pidió
commitear. Es un reporte de una sola persona, sin plataforma, logs ni capturas en el repositorio; las secciones v5 a v8 conservan su
redacción original («sin probar») como histórico. La portada (`assets/cover_src.jpg`, arte de SEGA / SNK Playmore) se versiona
a petición del usuario, y el Makefile la convierte con Pillow.
