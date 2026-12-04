# Estudio: input lag del port de KOF XI para Dreamcast

## Objetivo

Determinar por qué el port de Dreamcast presenta más latencia de control que
Atomiswave directo y localizar el primer punto donde aparece la diferencia:

1. adquisición del input (Maple);
2. espera o consumo del input por el juego;
3. actualización de la simulación;
4. renderizado y presentación/vblank;
5. salida de vídeo y pantalla.

El resultado esperado es un diagnóstico con evidencia y, solo después, una
lista de cambios pequeños, reversibles y medibles.

## Regla de validez: medir el producto original

La comparación principal se hará con el **GDI original ejecutándose en una
Dreamcast real** y el **juego AW original en hardware Atomiswave real**.
No usar como sustituto:

- `dream-recomp`, intérprete, JIT o traducción AOT;
- Flycast u otro emulador;
- perfiles de ciclos guest o estimaciones del coste SH-4;
- instrumentación, hooks o parches dentro del binario para obtener la cifra
  principal.

Estas rutas pueden servir luego para probar una hipótesis concreta, pero no
para afirmar cuánto lag tiene el port nativo. La inspección estática del GDI no
añade ciclos a la medición y se tratará como evidencia explicativa, no como
medida de latencia.

## Medición primaria: fin-a-fin y sin instrumentación invasiva

### Preparación

- Comparar el mismo monitor y la misma ruta de captura/display para ambas
  máquinas; anotar resolución, frecuencia, conexión de vídeo, escalador y
  opciones de baja latencia.
- Mantener el mismo mando físico/botón, cable y método de conexión cuando sea
  posible. Si no, documentar la diferencia de entrada como factor de confusión.
- Usar una escena repetible y una acción cuya primera respuesta visual sea
  inequívoca (por ejemplo, inicio de salto desde reposo); evitar ataques con
  startup largo o estados que dependan del rival.
- Dejar calentamiento y condiciones de juego iguales; alternar AW/DC para
  reducir deriva de configuración.

### Captura

- Preferencia: cámara de alta velocidad que vea simultáneamente el contacto del
  botón y la primera región de pantalla que cambia. A 240 fps, cada muestra
  equivale a 4,17 ms; subir la velocidad si está disponible.
- Mejor si se dispone de adquisición eléctrica/óptica: registrar cierre del
  botón y un fotodiodo sobre un área de pantalla con cambio visible. No conectar
  sondas a la consola ni alterar la señal del mando sin aislamiento apropiado.
- Hacer al menos 30 pulsaciones por plataforma, distribuidas aleatoriamente
  respecto al refresco. Repetir por separado con cada conexión de vídeo que se
  quiera evaluar.
- Reportar distribución (mediana, percentiles 10/90, mínimo/máximo), no solo
  promedio. Mantener vídeo bruto y hoja de anotación con los eventos.

Esta medición incluye mando, juego, vídeo y pantalla. Por eso la comparación
requiere que la cadena de display sea común y que las diferencias restantes
queden declaradas.

## Investigación estática del GDI

Usar el GDI preservado y calcular hashes antes de analizar. No modificar los
tracks originales. Trabajar sobre copias para extracción o desensamblado.

1. Confirmar revisión del port, layout de `track03.iso`/`track04.iso`, carga del
   ejecutable y diferencias conocidas frente al payload AW.
2. Localizar inicialización y descriptores Maple: `SB_MDSTAR`, `SB_MDEN`,
   `SB_MDST`, selección de trigger, DMA e IRQ de finalización.
3. Seguir el flujo desde el buffer/respuesta del mando hasta las estructuras de
   botones del juego: frecuencia de consulta, polling síncrono, waits, doble
   buffering o consumo en un callback/frame.
4. Seguir la sincronización de vídeo: configuración SPG/PVR, interrupciones de
   vblank, esperas activas y cambios de framebuffer. Distinguir el bucle de
   juego del loop de presentación.
5. Comparar con la ruta equivalente de AW cuando exista evidencia para el
   hardware/código original. No inferir coste de ejecución por contar
   instrucciones solamente.
6. Mantener un registro de direcciones, bytes, hipótesis, evidencia y confianza.
   Toda conclusión dinámica que no pueda probarse estáticamente queda marcada
   como pendiente de medición.

Las búsquedas de constantes de registros Maple son solo puntos de entrada:
una coincidencia en literal pool o tabla no identifica por sí sola una rutina
ejecutada ni prueba su cadencia. Para desensamblar, validar referencias cruzadas
y distinguir código de datos antes de nombrar funciones.

## Separación de causas

| Evidencia | Interpretación permitida |
|---|---|
| DC y AW difieren fin-a-fin, con el mismo display | Confirma una diferencia total; todavía no atribuye causa |
| Variación alta según fase de refresco, similar en ambas | Probable cuantización normal por frame |
| Port tiene colas/picos adicionales o saltos de frame | Investigar deadline misses, pacing y render |
| Código muestra Maple leído solo en una fase tardía del frame | Hipótesis de polling tardío; requiere prueba dinámica |
| El input se adquiere pronto pero la reacción visible se retrasa | Investigar consumo de input, lógica, render o presentación |
| Diferencia cambia al variar solo conexión de vídeo/display | Atribuir esa parte a salida/scanout/display, no al driver Maple |

No atribuir a Maple una diferencia que pueda explicarse por la fase de muestreo,
por un frame perdido, por la conversión de vídeo o por el display.

## Pruebas dinámicas posteriores (solo con hardware real)

Si la medición primaria y el análisis estático dejan ambigüedad:

- Primero usar captura externa pasiva y repetible.
- Después, y solo si hace falta, probar una variante aislada del port en una
  copia del GDI. Un cambio por ensayo; conservar el original y verificar el
  hash/diff de cada copia.
- Medir la misma acción y configuración antes/después; aceptar una mejora solo
  si baja la distribución de latencia sin introducir frames perdidos, tearing,
  cambios de velocidad, fallos de input o regresiones de gameplay.
- Evitar instrumentar el bucle crítico. Si se necesita instrumentación interna,
  tratar su resultado como diagnóstico secundario y cuantificar primero el
  overhead frente al binario intacto.

## Entregables y cierre

- Informe fechado con hashes de GDI/ROM, configuración de hardware/display,
  receta reproducible, capturas, datos por pulsación y límites.
- Mapa estático con ruta de Maple, punto(s) de consumo por el juego y
  sincronización/presentación, citando direcciones y bytes verificables.
- Tabla de hipótesis confirmadas, descartadas y no resueltas.
- Recomendación priorizada de pruebas o cambios; no aplicar optimizaciones
  hasta tener una causa respaldada.

El estudio se considera concluido cuando la diferencia fin-a-fin se reproduce
en condiciones controladas y cada causa queda atribuida con evidencia o
explícitamente como no resuelta. Un PASS del recomp/emulador no sustituye este
criterio.

## Estado y relación con el plan maestro

Plan de estudio pendiente como solicitud lateral. No cambia el orden ni el
estado de P1–P6/C0–C3, y no desplaza el frente lateral vigente. El inicio de
trabajo que pueda cambiar prioridades debe registrarse según `AGENTS.md`.

Primera pasada estática del GDI: [informe del 15-nov-2026](../research/runtime/dreamcast-input-lag-static-2026-11-15.md).
El mismo informe corrige el mapeo de direcciones del GDI (`0x8C010000 + offset`)
y clasifica la espera por retorno `1` dentro de una ruta que procesa una
estructura `SMLT`; no está demostrada como polling de input en combate. El loop
de frame y el consumo de botones siguen pendientes. El seguimiento más reciente
confirma que `0x8C05264E` instala `0xA05F6C00` en un objeto y que las rutinas
`0x8C052670`/`0x8C05279A` recorren cuatro estados de puerto, pero no establece
todavía la cadencia. Hay una cadena provisional desde `0x8C05A9C0` por
`0x8C021D90` y `0x8C03A8B8` hasta el servicio por puerto; no demuestra ejecución
en vblank ni por frame. El barrido de referencias literales a los estados y
buffers de puerto no localizó un consumidor de gameplay directo; queda rastrear
la copia/entrega indirecta de los paquetes. Las rutinas Maple y los helpers de
copia examinados son byte-idénticos al payload Atomiswave en los rangos
registrados en el informe, así que la hipótesis de un buffer/destino intermedio
sigue abierta. Esto no equivale a medir latencia ni a cerrar el estudio.
El seguimiento posterior confirma que `0x8C0F91BC` copia cinco bytes a un buffer
pasado por el caller, pero el caller `0x8C0D9F10` pertenece al aplicador de
GAME SETTINGS: `0x8C369E14–0x8C369E16` son campos de configuración, no una ruta
de input de combate demostrada. `0x8C063228` consume `0x8C369E14` para elegir IDs
de texto del menú, no para la simulación. El dispatcher `0x8C0F8D08` usa
descriptores y callbacks aún no identificados como Maple/input. Próximo: separar
este flujo de configuración y localizar un consumidor gameplay de la respuesta
Maple y el punto de lectura en el loop de frame.
El seguimiento más reciente establece que `0x8C0529D2` y `0x8C052A28` escriben
words de 32 bits en `base+0x14` y `base+0x18` de cada bloque `0xA100xxxx`;
construyen campos por puerto y no copian una respuesta Get Condition al juego.
Siguiente: seguir quién completa esa transacción y el destino de respuesta desde
el descriptor/DMA, sin equiparar todavía esos campos a botones.
El cruce adicional confirma que `0x8C0528F4` toca `0xA05F6908` con
`0x08000000`, mientras el tramo inspeccionado del dispatcher
`0x8C03AEA0–0x8C03B0D8` prueba máscaras `0x0F00` y menores y usa callbacks
guardados en globals sin valor de runtime resuelto. Compartir el registro no
establece que sea la finalización Maple. Próximo paso: resolver el registro de
callbacks y el descriptor DMA de respuesta antes de seguir buscando el lector
de botones y el loop de frame.
Se identificó el mecanismo genérico: `0x8C0390FC` registra callback y argumento
por código de evento, y `0x8C03931C` despacha los registros. El grupo
`0x8C03AC44` registra `0x0900`, `0x0A00` y `0x0A20`, pero no se vinculó a Maple;
sigue pendiente el enlace con el handler/destino DMA de Get Condition. El
barrido ampliado encuentra varios otros callsites de `0x8C0390FC` con callbacks
distintos para `0x0900` y otros eventos, sin referencias literales a las rutinas
Maple. Se corrigió también el offset de la tabla MMIO: los pares con
`0xA05F6C04/10/14` están en `file+0x9CA8` (`0x8C10ACA8`), no en
`file+0xFACA8`; la lista desde `file+0xD200` incluye MDSTAR/MDTSEL, pero no
prueba una transacción ni señala el buffer de respuesta.
El primer acceso operativo ya localizado vuelve a cargar `obj+0x10F4` y escribe
`1` en `base+0x14` (`0xA05F6C14`, MDEN) en `0x8C050096`; la rutina también limpia
y vuelve a habilitar ese registro. El callback de evento `0x0900`,
`0x8C03A9E4`, llama a `0x8C03AAB6`, que escribe en `MDSTAR` una dirección
alineada derivada de `0x8C147B94`, crea el header del
descriptor en su alias no-cacheado y activa `MDAPRO` (`base+0x18`). Llama a
`0x8C050F58` con código Maple `9`, candidato Get Condition, que modifica un
anillo en `obj+0xFCC/0xFD8/0xFDC`. Siguiente: identificar el puntero de retorno
DMA dentro del anillo y seguirlo hasta sus lectores; el buffer de respuesta,
consumidor gameplay y loop de frame aún no están localizados.
El corte posterior enlazó slots `obj+0xFE8 + counter*96 + 4*port_offset`,
asignados por `0x8C050F58`/`0x8C050B94` mediante `0x8C052620`, con el patrón
de slots que lee `0x8C0513B8` al procesar datos por puerto. La tabla
`0x8C10D0D8` da offsets 0/6/12/18 (24 bytes entre puertos); tras validar el
primer word, el parser puede copiar bytes a campos derivados del registro
`obj+4+port*16`. Sigue sin probarse que el puntero de slot sea exactamente el
destino MDSTAR, y esos campos no se han seguido hasta el consumidor gameplay.
`0x8C052620` ya quedó resuelta: devuelve solamente `r4 & 0x0FFFFFFF`; el
llamador guarda ese puntero normalizado en el word siguiente de un elemento
del anillo `obj+0xFCC`. Esto no demuestra destino de retorno: el MDSTAR externo
apunta al bloque derivado de `0x8C147B94`, así que el próximo corte debe seguir
quién retira/consume el anillo `obj+0xFCC` y determinar el papel de sus campos.
Luego hay que xrefear `obj+4+port*16` hasta lectores gameplay; el código
genérico de transformación de dispositivos aún no prueba esa conexión ni el
loop de frame.
Los accesos revisitados clasifican `0x8C050B04`, `0x8C050F58` y
`0x8C05128C/2F0/354` como productores (tags `0x700/0x300/0x200/0x400`); el
parser `0x8C0502E8` recorre `obj+0xFE8`, no el cursor `obj+0xFCC`. No apareció
el dequeue. `0x8C03AAB6` activa MDAPRO, llama al productor `0x8C050F58` y
actualiza `0x8C147B60` a partir de `0x8C147B58`, pero no se ve ahí lectura de
`obj+0xFCC`. Siguiente: seguir el buffer/trabajo devuelto por `0x8C050F58` al
constructor de la lista DMA y continuar por separado los lectores del estado
por puerto.
Auditoría inicial de 11 referencias a `obj+0xFCC`: las dos rutinas productoras
grandes también hacen peek de `*(base)` para validar/seleccionar puerto, pero
no avanzan el puntero base ni retiran/copían la entrada; no clasificar ese peek
como consumo. No se encontró store a MDSTAR derivado directamente de esos slots.
La llamada concreta desde `0x8C03AAB6` pasa `r5=9` y `r4=6*(contador-1)`:
`contador-1` está en `sp+4` antes de dos pushes y se vuelve a leer como
`[sp+12]` con el SP desplazado. Así, `r4` es un índice/offset usado contra
`0x8C10D0C0` en `0x8C050F58`, no el puntero Maple. El valor de retorno de
`0x8C050F58` no se guarda en `0x8C03AAB6`; el enlace con la lista DMA debe
establecerse por efectos laterales y el consumidor del anillo.
El barrido de callers directos de `0x8C050F58` encontró solo el `jsr` de
`0x8C03AB3C`; la rutina retorna `*(obj+0x28+44*r4+24)` y ese caller lo ignora.
El retorno no da un puente adicional: hay que localizar el lector/constructor
que consuma las escrituras laterales del anillo.
El orden de instrucciones es MDSTAR (`0x8C03AB14`), MDAPRO (`0x8C03AB1E`),
productor (`0x8C03AB3E`) y actualización de `0x8C147B60` (`0x8C03AB48`).
Es una posible frontera de pipeline que queda pendiente de contrastar; no
prueba el instante de finalización ni explica por sí misma la latencia.
El barrido de callers ubica `0x8C052670` solo en `0x8C03A85A`, dentro de la
secuencia de inicialización `0x8C03A820–0x8C03A878`; recorre los cuatro
puertos y prepara/valida sus respuestas. `0x8C05279A` solo aparece llamado
directamente desde `0x8C03A8C6`, también en una secuencia de inicialización.
Sus estados `0x8C1220E0–0x8C122100` siguen sin puente probado a gameplay.
Esto acota dónde continuar: resolver el callback/copia que entrega esos
resultados al juego antes de atribuirles lectura por-frame o latencia.
El análisis de argumentos de `0x8C0529D2/0x8C052A28` muestra que pasan un
scratch local como fuente y `base_Maple+0x14/+0x18` como destino a
`0x8C03A60C`; el helper copia desde la fuente hacia el destino. Son wrappers
de preparación/escritura hacia Maple, no la copia de respuesta a gameplay.
Próximo: seguir el productor y consumidores por flujo de punteros/callback de
`0x8C1220E0–0x8C122100`; el anillo `obj+0xFCC` sigue sin consumidor conocido.
Nuevo hallazgo: existe otro mecanismo de callbacks en `0x8C147908`, procesado
por `0x8C03B1F8`: recorre 48 registros de 12 bytes, limpia el callback en
`+8` y lo invoca con datos de `+0/+4` y resultados de helpers. `0x8C03BF58`
registra esos tres campos, y varios wrappers Maple vuelven a `0x8C03B1F8`
tras su operación. Es un posible puente a la capa superior, distinto de
`obj+0xFCC`; aún no está identificado el callback del trabajo Maple código 9
ni probado un lector gameplay. Próximo: rastrear quién registra ese puntero
dinámico y seguir su destino.
Para Maple código `9`, `0x8C03C1B0` es el wrapper que llama a `0x8C051DB8`;
si la operación retorna positivo, registra el `r5` original en el slot
`0x8C147908+8` mediante `0x8C03BF58`, donde luego `0x8C03B1F8` lo invoca.
El callback es suministrado por el caller de `0x8C03C1B0`, no por el builder.
No se halló caller directo ni puntero alineado a `0x8C03C1B0`; falta resolver
la tabla/API indirecta y el destino dinámico. El otro caller de `0x8C051DB8`
(`0x8C04FF6C`) procesa registros `obj+0x28+44*i` y no registra en
`0x8C147908`, por lo que es una ruta distinta.
Se cotejó el inventario estático: `call_site_inventory.tsv` clasifica los
call-sites internos `0x8C03C1C8/1EA/214` como indirectos sin target, y
`function_reachability.tsv` no marca la función como alcanzada directamente ni
address-taken (no es un conteo de callers); escaneos de palabras de puntero
alineadas y byte a byte tampoco la hallan.
Así que el valor real de `r5` y el destino callback no se pueden fijar desde
las referencias actuales; no equiparar esta ruta con el callback de evento
Maple `0x8C03A9E4`. Solo queda como límite a resolver mediante evidencia de
dispatch/API indirecto, sin inferir un consumidor gameplay.
Se revisó además el registro genérico `0x8C15C250` (slots de 28 bytes):
`0x8C05A5E0` salta al puntero de `+12` y `0x8C05A612` puede invocar el de
`+16`; `0x8C05A680` carga `+16` desde `r5` pero no tiene caller estático.
No aparece `0x8C03C1B0` como valor/alias en ese registro ni en el payload, así
que no se puede afirmar que sea su dispatcher. Próximo: hallar el caller/API
externo que registra esas entradas o un artefacto de arranque que las rellene;
sin eso el valor de `r5` y el callback permanecen dinámicos/desconocidos.
Se siguió además el bootstrap desde `0x8C010000`: tras limpieza/init indirecta
de tablas en `0x8C108B68–0x8C108BF8`, transfiere a `0x8C05AA44`; no hay
referencias literales a `0x8C05A680`, `0x8C03C1B0` o `0x8C15C250` en el tramo
de bootstrap. `track01.iso` solo contiene archivos de texto; la raíz de
`track03.iso` contiene `0GDTEX.PVR` y `1ST_READ.BIN` (extent local 405000,
1,189,920 bytes), sin punteros/aliases a los tres objetivos escaneados. Las
pistas de soporte no revelan caller externo. Próximo paso concreto: seguir las
inicializaciones que ejecuta `0x8C05AA44` y los dispatchers de las tablas
`0x8C108Bxx`; aún no afirmar que registren callbacks de input.
Ese seguimiento encontró que `0x8C05AA44 -> 0x8C05AC40 -> 0x8C05A8FC ->
0x8C05AA20 -> 0x8C010374` despacha rangos de init: el primero está vacío y
el segundo contiene solo `0x8C05D0D0`. Este último llena campos `+8` de
registros `0x8C126DF8–0x8C127188` con punteros `0x8C10FF50–0x8C1102E0`,
sin referencia a `0x8C15C250`, `0x8C05A680` o `0x8C03C1B0`. Los rangos de
`0x8C0103D8` también están vacíos. `0x8C05AC6E` limpia y prepara globals
`0x8C1890FC–0x8C18910C` mediante servicios de configuración/asignación, pero
no referencia directamente la tabla `0x8C15C250`. Próximo: seguir esos
servicios/indirectos de `0x8C05AC6E` y sus buffers; mantener separado el
anillo `obj+0xFCC` y exigir evidencia antes de asociarlo a input.
Seguimiento: `0x8C010CEE` consulta `0xA05F689C`, usa un hook indirecto en
`0x8C1164C8` y limpia `0x8C1164CC/0x8C1164D0`; `0x8C0F627E` devuelve un
booleano basado en `0x8C02260C`. `0x8C05AC6E` asigna buffers de tamaños
`0x10000/0xBB80/0x13880` mediante `0x8C02193A`, guarda resultados en
`0x8C1890FC–0x8C18910C` y los pasa a configuradores. `0x8C02193A` y el
liberador `0x8C021A08` despachan mediante `*(*(0x8C135184))`, tabla fuera del
payload track04. No aparecen refs desde esta ruta a `0x8C15C250`,
`0x8C05A680`, `0x8C03C1B0` ni al estado Maple; no inferir que sean buffers de
input. Próximo: resolver si la tabla runtime existe en otra evidencia; en
paralelo, volver a la ruta Maple/anillo sin mezclar este subsistema genérico.
El barrido de la base RAM `0x8C15C250` da solo tres xrefs
(`0x8C05A5E4/0x8C05A622/0x8C05A68C`): las dos primeras leen registros y
`0x8C05A680` escribe `record+16 = r5`, sin caller estático localizado.
`0x8C05A612` invoca ese campo indirectamente; las dos referencias que pasan
`0x8C05A612` como callback a `0x8C03C23C` no lo enlazan con
`0x8C03C1B0`. El soporte `track03.iso` apunta al `1ST_READ.BIN` de track04 y
no aporta otro ejecutable/caller. Límite actual: el `r5` de registro y su
destino no se resuelven desde el payload; no se ha probado que lea estado de
puerto o que pertenezca al loop de juego.
Auditoría ampliada del cursor `obj+0xFCC`: 18 instrucciones `mov.w` PC-relativas
referencian el offset tanto en DC como en AW (idénticas); además de productores,
`0x8C04FD16`/`0x8C050876` restauran el cursor desde `obj+0x10A8`. `0x8C0525B4`
lee `*(obj+0xFCC)` y pone el bit `0x80000000` en el word apuntado. Se invoca
desde `0x8C04FB1E`, `0x8C04FDFE`, `0x8C04FFAA` y `0x8C052586`. No mueve el
cursor ni actualiza contadores, así que no demuestra dequeue; puede marcar el
límite del buffer, pero el significado del word terminal sigue pendiente.

`0x8C05010E–0x8C050140`, `0x8C04FFC8` lee
`obj+0x10A8[obj+0x10B8]`, lo normaliza con `0x8C052620` (`&0x0FFFFFFF`) y lo
escribe en `*(obj+0x10F4)+4`. Se identificó que `0x8C05264E`, llamado desde
`0x8C050AF6`, inicializa `obj+0x10F4 = 0xA05F6C00`; por tanto el store va a
`0xA05F6C04` (MDSTAR según el mapa MMIO documentado). A continuación
`0x8C05014C` escribe `1` en `0xA05F6C18` (MDAPRO). El puntero de la tabla sí
llega a la programación/activación de Maple DMA. `0x8C050178–0x8C05018A`
recarga el slot alterno en `obj+0xFCC`; el lote llamado desde la misma rutina
marca antes el slot activo. La rutina empieza en `0x8C04FFC8` y tiene dos callers
encontrados (`0x8C03B032/0x8C03B062`), dentro de un flujo que escribe `0xF00`
en `0xA05F6908` y llama a `0x8C03B1F8`; falta demostrar qué rol tiene ese
hardware status en la ruta. `obj+0x10F4+4` no es un campo RAM leído después
por código identificado: es el store MMIO a MDSTAR. Próximo: seguir la
estructura/formato del buffer apuntado por MDSTAR hasta la recepción/parser
por puerto y localizar su consumidor gameplay; no se ha probado aún ese enlace
ni una causalidad sobre la latencia.
Orden probado dentro de `0x8C04FFC8`: lee y normaliza `buffer[índice]`, conmuta
`obj+0x10B8` con XOR 1 y luego carga el slot alterno en `obj+0xFCC`. Al salir,
el cursor apunta a la otra entrada, no a la recién normalizada.
Refinamiento de flujo: `0x8C04FFC8` llama directamente a `0x8C04FE7C` en
`0x8C0500FA`; el lote de esa rutina termina llamando al marcador en
`0x8C04FFAA`. Al volver, `0x8C04FFC8` lee y normaliza
`obj+0x10A8[obj+0x10B8]` antes de conmutar el índice. El índice no se modifica
dentro de `0x8C04FE7C`, por lo que el mismo slot de la tabla está seleccionado
durante el lote y la lectura posterior. Esto relaciona el marcador con la
programación del puntero destino y la activación de Maple DMA dentro del mismo
control flow. No demuestra qué formato tiene el buffer/word terminal ni enlaza
la respuesta con input de gameplay o la latencia.
Seguimiento de recepción/parser: `0x8C0502E8` itera cuatro entradas, comprueba
un byte en `obj+0xF90 + {0,6,12,18}` y llama a `0x8C0513B8` para las activas.
El parser lee el slot indirecto en `obj+0xFE8 - counter*96 + 4*{0,6,12,18}`,
rechaza words `0xFFFFFFFF`/`0xFF00` y, con `obj+0x10C4 == 1`, deriva estado
por puerto en `obj+4+port*16`. No se halló en este corte una copia directa
desde `obj+0x10A8[index]`/MDSTAR hacia `obj+0xF90` o `obj+0xFE8`; por tanto,
el tramo DMA → respuesta almacenada → parser permanece abierto. Próximo:
identificar el escritor de los slots FE8 y cotejar las direcciones/bytes con
el buffer MDSTAR; luego seguir el estado por puerto a lectores gameplay.


## Hallazgos del 22-nov-2026

Comparación del port con el original y arranque en dream-recomp: Maple no cambió; lo nuevo es una lectura de disco bloqueante. Ver [informe](../research/runtime/dreamcast-lag-gdrom-sincrono-2026-11-22.md). Sin medición en hardware.

Carga de lectura medida en el recomp AW (una lectura de ~30 KB por segundo en combate, ~1 MB al entrar): informe. No se midió el tiempo por lectura en GDEMU ni hardware.

Prueba en Flycast (AW frente a DC, 14 saltos cada uno, mediana 185 ms en ambos; solo software, no hardware): [informe](../research/runtime/dreamcast-input-lag-flycast-2026-11-22.md).

El port de DC ya corre y renderiza en dream-recomp (faltaba el parche UTLB `0005`): ver `dreamcast/recomp-dc/README.md`, sección «Causa del bloqueo». Con eso el experimento E2 (lecturas de disco por frame en combate) es ejecutable; sin medición en combate todavía. Sin medición en hardware.

Actualización: el port también suena en dream-recomp con el parche `0010-aica-32bit-keyon` (148 key-ons) y el loader con menú guarda en la VMU y arranca el juego en dream-recomp y Flycast; ver `dreamcast/recomp-dc/README.md`. Sin medición en hardware.
