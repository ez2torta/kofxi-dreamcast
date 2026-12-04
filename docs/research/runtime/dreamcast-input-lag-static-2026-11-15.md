# Primera pasada estática: input y sincronización del GDI Dreamcast

**Fecha:** 2026-11-15
**Alcance:** inspección offline de `King of Fighters XI GDI/track04.iso`; no se
ejecutó el binario, recomp, intérprete ni emulador. No se modificó el GDI.

## Identidad y receta

GDI analizado: `track04.iso`, 1,191,936 bytes (582 sectores; el contenido
ejecutable declarado ocupa 1,189,920 bytes), SHA-256
`93c36dae070118d1f541d06778e0c70ac6e6589efe4bb78c3bd2224287b1c609`.
La copia no está versionada en el repositorio; el hash permite identificar la
imagen local. El mapeo de offsets a direcciones sigue el
análisis del GDI:
dirección guest = `0x8C010000 + file_offset`. La nota de mapeo de la versión
inicial de este informe y su primera corrección estaban desplazadas `+0x100`;
se corrigen abajo.

Desensamblado offline con Capstone 5.0.7, SH-4 little-endian. Se validaron
manualmente los literal pools de las referencias citadas. Los barridos lineales
pueden interpretar tablas y datos como instrucciones; por eso una coincidencia
obtenida solo por barrido no se considera código ejecutable.

## Hallazgos

### 1. Rutina candidata de lectura: wrapper, no acceso Maple directo

El bloque en `track04.iso+0xBAE0` (guest `0x8C01BAE0`) tiene un prólogo que
guarda `SR`, eleva `IMASK` a 15 y llama indirectamente a `0x8C031F78`. Si esa
llamada devuelve cero, copia un campo de la estructura de entrada a la salida;
después restaura la máscara anterior. El bloque no lee registros Maple ni
contiene un bucle de espera local.

El destino `0x8C031F78` hace comprobaciones condicionales y puede llamar a otro
helper; en el cuerpo revisado no hay una espera ocupada por vblank ni por Maple.
La duración y la frecuencia de esa ruta dependen de quién llama al wrapper y de
los datos de runtime. El aumento temporal de `IMASK` es una pista para revisar
si la ruta se ejecuta con frecuencia o mantiene interrupciones enmascaradas
durante una operación larga, pero este desensamblado no prueba que ocurra en el
combate ni que explique latencia.

### 2. Referencia a Maple DMA: configuración visible, polling no demostrado

En `track04.iso+0x4264E` (guest `0x8C05264E`) hay un helper corto que carga
`0xA05F6C00` y lo almacena en el campo `+0x10F4` del objeto apuntado por
`0x8C15B160`. La anotación previa `+0x266C` era incorrecta: el literal word
junto a la instrucción es `0x10F4`; no aparece un word literal `0x266C` usado
por este helper.
Esto es consistente con instalar la base de registros Maple en una estructura
de dispositivo. No es, por sí solo, una transferencia ni una lectura de mando.

Las direcciones `0xA05F6C04`, `0xA05F6C10` y `0xA05F6C14` (MDSTAR, MDTSEL y
MDEN) aparecen como pares dirección/valor en la tabla de datos de
`track04.iso+0x9CA8` (guest `0x8C10ACA8`), no en `+0xFACA8`; una nota anterior
tenía ese offset incorrecto. Otra lista de registros MMIO empieza en
`track04.iso+0xD200` (guest `0x8C10D200`); la función `0x8C058090` recorre 69
entradas de esa lista mediante helpers indirectos. En su subrango
`0x8C10D240..0x8C10D254` figuran `0xA05F6800/04`, `0xA05F6810/14` y
`0xA05F6C04/10`. Esta enumeración de direcciones no demuestra que se programe
una transacción Maple ni identifica el destino DMA; `MDEN` está en la tabla de
pares de `0x8C10ACA8`, no en ese subrango de la lista.

La búsqueda de referencias PC-relativas directas al bloque Maple sigue sin
cubrir accesos mediante punteros, callbacks ni SDK genérico, por lo que no se
puede concluir que el Maple driver carezca de esperas.

En las rutinas inspeccionadas no aparece un `while` evidente leyendo un bit de
Maple DMA hasta que cambie. **No queda probado** que el driver completo carezca
de ese patrón.

Como contexto separado, el informe de la ruta AW directa
registra sondeos Maple por frame en los cuatro puertos (Device Request y Get
Condition para A/B). Es evidencia del comportamiento AW medido, no de la
cadencia del driver del GDI Dreamcast; no permite compararlos en coste ni
latencia.

### 3. `SPG_STATUS`: lecturas halladas, pero no el wait de presentación

El binario carga el puntero `0xA05F810C` (`SPG_STATUS`) en dos bloques de código:
`track04.iso+0x2B086` (guest `0x8C03B086`) y
`track04.iso+0x2B268` (guest `0x8C03B268`). En el contexto local, el valor se
lee, se enmascara y se copia/procesa; no se ve una rama de retorno inmediata que
espere a que se altere el valor leído.

Esto no descarta sincronización por interrupción, una espera en otra rutina, ni
una espera en helpers indirectos. Tampoco identifica todavía el bucle principal
de frame ni el instante en que el juego consume el mando.

## Evaluación preliminar

- La inspección **no encuentra evidencia estática positiva**, en estos bloques,
  de que Maple sea lento por un polling ocupado del bit DMA.
- Sí hay una configuración Maple y una rutina de input que mantiene una sección
  crítica alrededor de una llamada indirecta. Es un punto concreto para seguir,
  no una atribución de causa.
- Las lecturas de `SPG_STATUS` encontradas no parecen ser por sí mismas una
  espera activa de vblank. El mecanismo de presentación todavía no está
  localizado.
- Por lo tanto, solo con esta pasada no se puede afirmar que el lag venga de
  Maple, de la CPU ni del vídeo.

## Próxima pasada estática

1. Construir referencias cruzadas de flujo de control para el helper de input y
   la configuración Maple; resolver sus callers y callbacks indirectos.
2. Seguir el buffer de respuesta de Maple hasta los campos de botones que lee
   el juego y determinar si se consume en cada frame o en otra fase.
3. Encontrar el loop de frame/presentación y el registro/IRQ que lo avanza;
   comprobar si hay espera ocupada, buffers alternos o una actualización
   desacoplada de vblank.
4. Comparar los hallazgos con la ruta AW original solo donde el código o las
   trazas existentes permitan una correspondencia demostrable.
5. Después, validar hipótesis con captura pasiva en hardware real. Esta pasada
   no modifica la aceptación de latencia fin-a-fin definida en
   [`plan-input-lag-dreamcast.md`](../../plans/plan-input-lag-dreamcast.md).

## Límites

No hubo ejecución en Dreamcast real, captura eléctrica/óptica, perfil, ni
comparación cronometrada contra Atomiswave. El análisis estático identifica
rutas candidatas, pero no prueba que se ejecuten durante una partida, cuántas
veces se ejecuten ni cuánto tiempo consuman.

## Corrección de mapeo y seguimiento

La fórmula correcta es `guest = 0x8C010000 + file_offset`: `track04.iso` es
`fmem1[0x100:]`, y el segmento de `fmem1` se carga en `0x8C010000`. La
coincidencia documentada en `track04+0x5665A` ↔ `0x8C06665A` confirma la suma.
La primera versión del informe **y su primera corrección** aplicaban un
desplazamiento erróneo de `+0x100`; los archivos y sus direcciones guest citados
arriba quedan corregidos con esta fórmula.

Con el mapeo validado:

- `track04.iso+0xBAE0` es `0x8C01BAE0` y contiene el wrapper con sección crítica
  descrito en el hallazgo 1.
- `track04.iso+0xC704` es `0x8C01C704`: carga el puntero a `0x8C01BAE0`, lo
  llama y repite hasta que el valor de salida sea `1`.
- La función que contiene el bucle compara una cabecera con el literal `SMLT`
  (`track04.iso+0xC690`, bytes ASCII `SMLT`), itera registros de longitud
  variable y llama a helpers de lectura/copia. Esto es consistente con
  procesamiento de una estructura/recurso, no con muestreo de input por frame.
  No se han resuelto sus callers dinámicos ni se demuestra que corra durante el
  combate.

La espera asociada a `SMLT` es una posible pausa de procesamiento/carga, no una
explicación demostrada del input lag normal. El wrapper sigue mereciendo
seguimiento por sus callers y frecuencia, pero no debe parchearse hasta
identificar si corre en la ruta de combate. El siguiente objetivo estático es
localizar el loop de frame y seguir desde él la adquisición y el consumo de
botones.

## Seguimiento del driver Maple

Se siguieron algunas referencias del bloque Maple para separar configuración de
servicio:

- `0x8C05264E` (`file+0x4264E`) lee el puntero global `0x8C15B160`, carga el
  literal `0xA05F6C00` y lo guarda en el campo `+0x10F4` del objeto apuntado.
  Esto confirma la instalación de la base de registros en un objeto; no muestra
  una transferencia ni una lectura de botones.
- Hay un caller indirecto candidato en `0x8C050AF6`, cuyo literal apunta a
  `0x8C05264E`. El contexto de registro/callback todavía no está identificado,
  así que no determina cuándo corre ese helper.
- `0x8C052670` comprueba el estado global `0x8C1220E0` y tiene cuatro bloques
  paralelos, uno por cada estructura de puerto. Para cada uno llama a
  `0x8C052958`; si devuelve `1`, llama a `0x8C0529D2` y `0x8C052A28`, y escribe
  el resultado en un estado por puerto. La secuencia es compatible con
  inicialización/consulta de dispositivos, pero los nombres y la cadencia no
  están demostrados.
- `0x8C05279A` recorre esos estados por puerto y llama a los mismos helpers de
  request/condition para los que el estado indica trabajo pendiente. Tiene
  una referencia desde `0x8C03A8B8`, que contiene una secuencia de llamadas a
  servicios del sistema.
- Los cuerpos `0x8C052958`, `0x8C0529D2` y `0x8C052A28` manipulan estado,
  argumentos y llamadas a helpers compartidos. La evidencia inspeccionada no
  basta para mapear todavía el buffer de condición a los bits de botones del
  juego, ni para afirmar que haya polling activo de los registros Maple.

### Dirección de los buffers en los wrappers por puerto

El seguimiento de argumentos concreta una parte antes ambigua: en `0x8C052670`
cada wrapper recibe uno de los cuatro valores `0xA1000400`, `0xA1000800`,
`0xA1001400` o `0xA1001800`. `0x8C0529D2` prepara un word cero en su stack y
llama `0x8C03A60C` para copiar un elemento de 32 bits al offset `+0x14` del
puntero recibido. `0x8C052A28` prepara otro word como
`0x5A00A500 | ((arg & 0xFF00) << 8)` y lo copia al offset `+0x18`. Para los
cuatro argumentos del caller, los valores resultantes son `0x5A04A500`,
`0x5A08A500`, `0x5A14A500` y `0x5A18A500`. Los argumentos del helper son
`r4=origen temporal`, `r5=destino`, `r6=4` (ancho), `r7=1` (un elemento);
la rama de ancho 4 de `0x8C03A60C` hace la carga y store de un longword.

Por tanto, estos dos wrappers **escriben campos en el bloque por puerto**; no
son la copia de una respuesta Get Condition hacia el buffer de gameplay. Esto
reduce el espacio de búsqueda: falta localizar dónde se completa/recibe la
transacción asociada a esos campos y cómo se conserva su respuesta. El barrido
de referencias directas a las bases `0xA100xxxx` solo había situado sus usos en
el servicio de `0x8C052678–0x8C0528C2`; por sí solo no encuentra el lector
posterior, que aún podría recibir un puntero o consumir un callback.

Esto avanza desde la instalación de la base Maple hacia una ruta de
request/condition por puerto, pero **no** identifica todavía el consumidor de
input en combate ni la frecuencia de adquisición. El siguiente paso es resolver
el contexto del servicio que la invoca y seguir el estado/buffer de condición
hasta los accesores que usa la lógica de juego.

### Enlace provisional con una ruta de servicio

Las referencias estáticas muestran esta cadena: `0x8C05A9C0` llama
indirectamente a `0x8C021D90`; esta rutina conserva/restaura `SR` alrededor de
una llamada indirecta a `0x8C03A8B8`; y dentro de esa última secuencia se llama
a `0x8C05279A`. La ruta conecta el servicio por puerto con un dispatcher o
callback de sistema, no con un caller de gameplay identificado. Aunque el
contexto es compatible con mantenimiento periódico, todavía no se ha
demostrado que `0x8C05A9C0` se ejecute una vez por frame, en vblank, ni durante
una pelea. Hace falta resolver cómo se registra/activa esa ruta y contrastarla
con el dispatcher de frame antes de asignarle cadencia.

### Cruce con el dispatcher de interrupciones: enlace parcial con Maple

Se comparó el bit habilitado por `0x8C0528F4` con el dispatcher en
`0x8C03AEA0–0x8C03B0D8`. El helper de Maple modifica el longword leído/escrito
en `0xA05F6908` con la máscara `0x08000000`. El dispatcher también consulta
`0xA05F6908`, pero los caminos examinados en `0x8C03AF18–0x8C03B0D0` prueban
máscaras cargadas de `0x0F00`, `0x0800`, `0x0400`, `0x0200` y `0x0100`, y
despachan callbacks desde globals como `0x8C147900`, `0x8C1478D0` y
`0x8C1478D8`. No hay en ese tramo una prueba explícita de `0x08000000` ni una
referencia literal a `0x8C052670`/`0x8C05279A` como callback del bit.

Compartir el registro MMIO no probaba por sí solo una relación con Maple; el
enlace llegó al seguir el destino registrado, no por la máscara del dispatcher.
El callback `0x8C03A9E4` registrado para evento `0x0900` desde `0x8C03AC44`
llama directamente a `0x8C03AAB6` (`bsr` en `0x8C03AA2C`). Ese helper construye
un descriptor y programa `MDSTAR`/`MDAPRO` usando el objeto Maple. Por tanto,
el evento `0x0900` sí alcanza una ruta de preparación/encolado de una
transferencia Maple. No demuestra todavía que sea la IRQ de finalización de
Get Condition ni localiza el buffer con la respuesta consumida por gameplay.

Se localizó la infraestructura de registro: `0x8C0390FC` toma `r4` como código
de evento, `r5` como callback y `r7` como argumento; mantiene registros
enlazados en una tabla. Cada registro guarda callback en `+0`, enlace en `+4`,
argumento en `+8` y evento en `+14`. El dispatcher `0x8C03931C` recorre esos
registros y llama al callback con `record+8` en `r4`. Un caller confirmado,
`0x8C03AC44`, registra los eventos `0x0900`, `0x0A00` y `0x0A20`, con callbacks
`0x8C03A984`, `0x8C03A9E4` y `0x8C03AB7C`.

Esto resuelve el formato de la tabla y el mecanismo genérico de despacho. El
callback `0x0900` anterior queda enlazado con la preparación de la transferencia,
pero no con certeza con su finalización/retorno Get Condition: no hay aún
asociación demostrada de `0x8C052670`/`0x8C05279A` a ese retorno. Sigue pendiente
identificar el destino de buffer y sus lectores de gameplay; tampoco se conoce
la cadencia por frame.

El barrido ampliado de callsites de `0x8C0390FC` confirma que se trata de un
registro genérico reutilizado, no de un registro Maple aislado: por ejemplo,
`0x8C01AF70` registra evento `0x0900` con callback `0x8C01ACA2`, `r6=0x00C0`
(campo auxiliar del registro) y `r7=0`; `0x8C02341A` registra `0x0900` con callback `0x8C0231E4`; y
`0x8C03E45C` registra `0x0900` con callback `0x8C03E69A`. Los registros incluyen
además otros códigos (`0x0A00`, `0x0A20`, `0x09C0`), todos con callbacks
distintos. Ninguno de esos callsites contiene una referencia literal al destino
Maple o a `0x8C052670`/`0x8C05279A`; por tanto, el catálogo de callbacks todavía
no da el enlace con la respuesta de mando.

En la función de inicialización de bloque `0x8C0507E0–0x8C050B00`, el caller
`0x8C050AF6` llega a `0x8C05264E` después de preparar y registrar campos del
objeto; es consistente con la instalación de la base `0xA05F6C00` en el objeto,
pero no pasa por el registro genérico `0x8C0390FC`. La referencia por sí sola no
demuestra que ese objeto se publique como callback IRQ ni revela qué método
programa `MDSTAR`/`MDEN`. El helper `0x8C03AAB6` analizado después lee ese mismo
campo `+0x10F4` para programar `MDSTAR` y activar `MDAPRO`; todavía no se ha
demostrado que el evento `0x0900` corresponda a la finalización Maple.

### Primer acceso operativo al registro Maple desde el objeto

El helper anterior establece `*(obj+0x10F4) = 0xA05F6C00`. En el código de
`0x8C050000–0x8C0500FA` se vuelve a cargar ese campo, y en `0x8C050096` se
escribe `1` en `*( *(obj+0x10F4) + 20 )`, es decir, en `0xA05F6C14` si el campo
conserva el valor instalado. En la misma rutina, `0x8C0500D2` escribe `0` en
ese mismo desplazamiento antes de reconstruir campos y `0x8C0500F8` vuelve a
escribir `1`. Por la base Maple `0xA05F6C00`, el desplazamiento `+0x14` es
`MDEN`: ya hay evidencia de un camino que habilita/deshabilita el registro
Maple DMA, no solo de una tabla de direcciones.

Se encontró además la escritura que faltaba en el helper `0x8C03AAB6`: lee
`0x8C147B94`, enmascara la dirección con `0x1FFFFFE0`, suma `0x20` y conserva
esa dirección en la pila; escribe un header `((contador-1)<<16) | 0x80000200`
en el alias no-cacheado `0xA0000000 | dirección`. Luego carga
`*(obj+0x10F4)` y almacena la dirección alineada en `base+4`
(`0xA05F6C04`, MDSTAR), antes de escribir `1` en `base+0x18`
(`0xA05F6C18`, MDAPRO). Es evidencia directa de programación de MDSTAR con un
descriptor Maple; el control de MDEN en `0x8C050096` está en otra rutina.

El mismo helper llama a `0x8C050F58` con el código `9` y punteros/datos
auxiliares. Esa rutina mantiene un anillo de descriptores/paquetes en campos del
objeto global apuntado por `0x8C15B160` (entre ellos `+0xFCC`, `+0xFD8` y
`+0xFDC`) y avanza índices mientras escribe words de control y datos. El código
`9` es compatible con Maple Get Condition, pero aún falta confirmar en este
flujo qué descriptor apunta al retorno DMA y cuál es su buffer de datos: el
`0xA000...` calculado arriba es el área del descriptor de salida, no se debe
confundir con el buffer de respuesta. Tampoco se ha seguido esa respuesta a
lecturas de botones de gameplay o al loop de frame.

Siguiente corte: seguir el anillo desde `0x8C147B94` y los campos
`obj+0xFCC/0xFD8/0xFDC` a través de los helpers de construcción y retirada de
paquetes (`0x8C050F58`, `0x8C05128C`, `0x8C0512F0`, `0x8C051354`), identificar
el segundo puntero de cada descriptor y localizar las lecturas posteriores de
ese destino.

### Primer enlace entre slots de retorno y el parser por puerto

El seguimiento de los accesos con literal `obj+0xFE8` da un enlace más
concreto. `0x8C050F58` y el camino paralelo `0x8C050B94` calculan un slot
direccionado como `obj+0xFE8 + counter*96 + 4*port_offset`; cargan el valor
de ese slot, lo pasan a `0x8C052620` junto con parámetros del paquete y guardan
el valor devuelto de nuevo en el slot (stores `0x8C051052`/`0x8C050CCA`).
`0x8C052620` normaliza/enmascara el argumento con `0x0FFFFFFF`. Esto prueba
que `obj+0xFE8` contiene slots de puntero asociados a esos trabajos/puertos,
pero no basta para afirmar que el valor sea directamente el destino DMA.

El parser `0x8C0513B8`, llamado desde el iterador de cuatro puertos
`0x8C0502E8`, calcula la dirección del slot de generación
`obj+0xFE8 - counter*96 + 4*table[port]`. La tabla en `0x8C10D0D8` contiene
`0,6,12,18`, con separación de 24 bytes en las posiciones consultadas. El
parser carga el puntero de ese slot y lee su primer word; rechaza `0xFFFFFFFF`
y `0xFF00`. Si `obj+0x10C4 == 1`, copia cuatro bytes y deriva campos de estado
actual/anterior en el registro por puerto `obj+4+port*16`.

El iterador `0x8C0502E8` también consulta, para cada puerto, un byte en
`obj+0xF90 + table[port]`; si es distinto de cero llama al parser con ese
índice. Es una condición de presencia/actividad en este camino, no el paquete
que el parser lee desde `obj+0xFE8`. La tabla `0x8C10D0C0` usada en
transformaciones de bytes (`0x8C050F58`) es otra tabla de valores/códigos, no
una referencia al buffer de MDSTAR.

La ruta anterior confirma que `0x8C04FFC8` programa
`obj+0x10A8[index] & 0x0FFFFFFF` en MDSTAR (`0xA05F6C04`) y activa MDAPRO.
Este corte no encuentra una copia directa de ese puntero ni de su contenido
hacia `obj+0xF90` o los slots `obj+0xFE8`. Por tanto, MDSTAR → respuesta Maple
→ anillo/parser por puerto sigue abierto: no se debe identificar el slot DMA
con el slot parser por coincidir en el mismo objeto. El parser transforma
datos por puerto, pero su relación con esa transferencia concreta no está
demostrada.

Siguiente paso: hallar qué completa `obj+0xFE8` (o los campos indirectos
guardados allí), comparar esas direcciones con el buffer normalizado a MDSTAR,
y después seguir `obj+4+port*16` a un lector gameplay. La evidencia actual
llega a extracción/cambio de bytes por puerto, no a un lector gameplay ni al
loop de frame.

### Resolución de `0x8C052620`: normalizador de dirección, no lector DMA

La rutina `0x8C052620` es de solo cuatro instrucciones útiles:
`r0 = r4 & 0x0FFFFFFF; rts`. No carga memoria, no consulta Maple MMIO ni crea
un buffer; devuelve el argumento con los cuatro bits altos eliminados.
En `0x8C050F58` (`0x8C05104A–0x8C051052`), el llamador carga un valor del slot
calculado en `obj+0xFE8`, lo pasa en `r4` a esa rutina y almacena el resultado
en `@r8`, que apunta al word siguiente del elemento actual del anillo
`obj+0xFCC`. El camino paralelo de `0x8C050B94` hace la misma operación en
`0x8C050CC2–0x8C050CCA`; también hay un uso en `0x8C05013A–0x8C050140`.

Por tanto, queda resuelto qué significa el retorno: una dirección normalizada
que se copia al siguiente word de un elemento del anillo/descriptor software.
Este camino de `0x8C050F58` no es el store a MDSTAR documentado en
`0x8C04FFC8`; los slots `obj+0xFE8` alimentan palabras del anillo `obj+0xFCC`,
mientras la otra ruta programa `obj+0x10A8[index]` en MDSTAR. Son caminos
distintos hasta que una dirección/copia común los enlace. Falta identificar
al consumidor del anillo para saber si son solicitudes TX, destinos RX o
ambos.

Como pista independiente de consumidores, `0x8C058804` solo recorre un buffer
de longwords y aplica `swap.b`/`swap.w` antes de escribir cada word de vuelta.
Las rutinas de `0x8C0516EE–0x8C051A88` sí validan/transforman bloques de estado
de dispositivo y llaman a helpers de normalización/copia (`0x8C058804`), pero
el barrido de este corte no enlaza esos bloques con el array de punteros
`obj+4+port*16` ni con un lector de botones del juego. No alcanza para afirmar
un consumidor gameplay o un punto del frame.

Siguiente paso: hallar quién completa los slots `obj+0xFE8` y compararlos con
las direcciones consumidas por `obj+0xFCC` y programadas en MDSTAR; después
cruzar `obj+4+port*16` con lectores de gameplay. `0x8C052620` por sí solo ya
no es un punto de búsqueda útil para el retorno.

### Clasificación de las operaciones encontradas sobre `obj+0xFCC`

El examen de los callers y accesos conocidos no encontró todavía un dequeue
demostrable. `0x8C050B04` es productor: avanza el cursor de `obj+0xFCC` según
`obj+0xFD8`, escribe words `0x700` en los slots añadidos y actualiza
`obj+0xFD8/0xFDC`. `0x8C050F58` también avanza el cursor y escribe el word de
control más el puntero normalizado por `0x8C052620`; `0x8C05128C`,
`0x8C0512F0` y `0x8C051354` agregan entradas con tags `0x300`, `0x200` y
`0x400`, respectivamente. `0x8C0502E8` recorre puertos/entradas de estado y
llama a `0x8C0513B8`, pero su fórmula usa `obj+0xFE8`, no consume el cursor de
`obj+0xFCC`.

Por ahora `obj+0xFCC` debe describirse como almacenamiento de trabajo que
estas rutinas producen, no como una cola cuyo consumidor ya se haya visto.
Un repaso ampliado de las instrucciones SH4 `mov.w @(disp,PC),Rn` que resuelven
el literal `0x0FCC` encuentra 18 xrefs, no 11: además de los productores,
incluye inicializaciones y el helper de finalización descrito abajo. Las
referencias de `0x8C050B04`, `0x8C050B94`, `0x8C050F58` y
`0x8C05128C/2F0/354` calculan stores a slots `base+índice*4`; los dos
productores grandes (`0x8C050B94` y `0x8C050F58`)
además leen `*(base)` y extraen bits del primer longword para elegir/validar
un puerto. Ese peek del primer elemento no viene acompañado por un avance del
puntero base ni por una copia/retirada del elemento; no es evidencia suficiente
para llamarlo dequeue. La ampliación añadió referencias a la inicialización
del cursor y al helper `0x8C0525B4`, documentadas abajo; ninguna es una
escritura de MDSTAR con el slot como dirección derivada.
En `0x8C03AAB6`, tras activar MDAPRO, se llama al productor `0x8C050F58` y se
actualiza `0x8C147B60` desde el contador `0x8C147B58`; esto establece un
acoplamiento temporal con el camino Maple, pero no muestra que ese callback
lea/retire las entradas de `obj+0xFCC`. El siguiente rastreo útil es seguir
los callers que ejecutan `0x8C0525B4` y determinar si algún consumidor lee el
word marcado o pasa el buffer a la rutina que construye/encadena la lista DMA.
En paralelo, el análisis de los lectores de
`obj+4+port*16` sigue pendiente; los accesos revisados prueban escritura de
estado por puerto, no consumo por la simulación de combate.

### Acceso adicional a `obj+0xFCC`: reset de cursor y marcado del word actual

La auditoría ampliada localiza dos stores que reubican `obj+0xFCC` al valor de
`obj+0x10A8`: `0x8C04FD16` y `0x8C050876`. Son reinicios/configuración del
cursor al buffer señalado por el campo `+0x10A8`, no retiros de una entrada.
El nuevo lector con efecto lateral es `0x8C0525B4`: carga
`cursor = *(obj+0xFCC)` y ejecuta `*cursor |= 0x80000000`. No incrementa el
cursor, no copia el word y no cambia `obj+0xFD8/0xFDC`; por ello no lo
clasifico como dequeue. Sí demuestra que, tras llenar buffers, el código
marca el word situado en la dirección actual del cursor.

Los callsites resueltos de ese helper están en `0x8C04FB1E`, `0x8C04FDFE` y
`0x8C04FFAA`, todos mediante un literal PC-relativo con destino
`0x8C0525B4`; hay además una llamada interna desde `0x8C052586`. En los dos
primeros, el helper corre tras un bucle de cuatro elementos y antes de que el
caller cambie campos del objeto compartido; el tercero se ejecuta al terminar
un bucle de 24 registros.

La búsqueda de consumidores encuentra la rutina que empieza en `0x8C04FFC8`,
llamada desde `0x8C03B032` y `0x8C03B062`. En `0x8C05010E–0x8C050140`, usando
el índice `obj+0x10B8`, calcula `obj+0x10A8 + 4*índice`, carga ese word y lo
pasa a `0x8C052620`, que devuelve `word & 0x0FFFFFFF`. El resultado se escribe
en `r8 = *(obj+0x10F4) + 4`; por tanto, la ruta limpia los bits superiores y
almacena el puntero en el registro MMIO situado a `base+4`.

La base no es un descriptor de RAM: `0x8C05264E` escribe el literal
`0xA05F6C00` en `obj+0x10F4` (el xref literal está en `0x8C052652`), y esa
función es llamada en la inicialización desde `0x8C050AF6`. Según el mapa
Maple ya documentado en este informe, el destino `0xA05F6C04` es MDSTAR.
Inmediatamente después del store a `base+4`, `0x8C05014C` escribe `1` en
`base+0x18` (`0xA05F6C18`, MDAPRO). Así que el puntero normalizado sí llega a
MDSTAR y el flujo programa/activa la transferencia Maple.

Más adelante, `0x8C050178–0x8C05018A` carga de nuevo
`obj+0x10A8[índice_conmutado]` y asigna ese valor a `obj+0xFCC`, de modo que
el helper de marcado puede preparar el slot alterno para el siguiente ciclo.

Los dos callers aparecen en una ruta que escribe `0xF00` en `0xA05F6908`,
invoca `0x8C03B1F8` y luego llama a `0x8C04FFC8`; uno conserva el retorno
para una rama de éxito/error y el otro repite la llamada en la otra rama.
El vínculo con Maple DMA se prueba aquí por los stores explícitos a
`0xA05F6C04` y `0xA05F6C18`, no por la interpretación de `0xA05F6908`.

### Enlace de control entre el marcador y el lector

La relación que faltaba entre las dos rutas sí aparece dentro de
`0x8C04FFC8`: en `0x8C0500FA` llama directamente a `0x8C04FE7C`. Esa función
procesa un lote (incluye el bucle de 24 entradas) y finaliza con la llamada a
`0x8C0525B4` en `0x8C04FFAA`. Al retornar a `0x8C04FFC8`, el flujo sigue en
`0x8C0500FE` y lee `obj+0x10A8[obj+0x10B8]` en `0x8C05010E–0x8C050140`,
antes de conmutar el índice en `0x8C050164–0x8C05016C`.

Así, en el mismo flujo de control: primero se ejecuta el lote que marca el
word apuntado por `obj+0xFCC`; después el caller lee la dirección de la entrada
seleccionada en `obj+0x10A8`, limpia sus bits superiores y la escribe en
`0xA05F6C04` (MDSTAR); luego activa `0xA05F6C18` (MDAPRO), y solo más tarde
conmuta el índice y actualiza
`obj+0xFCC` al slot alterno. No hay escritura a `obj+0x10B8` dentro del tramo
de `0x8C04FE7C`, por lo que el índice seleccionado por el caller se conserva
durante esa llamada. Esto enlaza el marcado con la preparación del valor de
destino en el mismo callback, y es evidencia más fuerte que la mera similitud
de offsets.

Queda por determinar el formato y contenido del buffer apuntado por MDSTAR, y
si el word marcado define su fin/longitud o tiene otro significado. El flujo
estático sí confirma programación de Maple DMA; todavía no enlaza esa respuesta
con el estado de puerto leído por el parser ni con su consumidor de gameplay,
y no explica por sí solo la latencia reportada.

Esto establece un lector/normalizador estático de words de `obj+0x10A8` y una
relación de flujo con el marcador, refinada abajo. No prueba que el word
marcado sea el mismo valor que el puntero/base normalizado; el valor
normalizado sí llega a MDSTAR. Tampoco vemos aquí un
avance de `obj+0x10B8` causado por la lectura (el avance/toggle aparece
después en `0x8C050164–0x8C05016C`). La clasificación prudente es
“consumidor del slot para programación de Maple DMA”, no consumidor gameplay
confirmado.

El orden local descrito antes se mantiene: al retornar de `0x8C04FFC8`, el
cursor queda preparado para el slot alterno. El hallazgo anterior de que el
marcador y la lectura están separados por una llamada directa queda refinado:
`0x8C04FE7C` marca antes de que `0x8C04FFC8` lea la entrada actual; la
correspondencia de la posición interior del buffer con el destino hardware
sigue pendiente.

El barrido independiente del payload AW (`kofxi_payload.bin`) produce los
mismos 18 xrefs a `0x0FCC` y el rango `file+0x42670–0x42950` es byte a byte
idéntico al de track04. Por tanto, este uso del cursor y del flag pertenece
al código compartido; no aparece aquí un consumidor exclusivo del port
Dreamcast. Próximo: seguir el formato del buffer que se programa en MDSTAR
hasta su recepción/parser por puerto y, después, identificar la lectura
gameplay de ese estado. Mantener separada la función del word marcado (límite
posible, aún no definido) de la activación DMA ya observada.

### Argumento real del productor llamado desde `0x8C03AAB6`

Se resolvió el argumento `r4` de esa llamada teniendo en cuenta el cambio de
SP dentro del caller: `0x8C03AAE6` guarda `contador-1` en `sp+4`; luego el SP
baja ocho bytes y la lectura `0x8C03AB32` de `[sp+12]` recupera ese valor.
Las instrucciones `0x8C03AB34–0x8C03AB3A` lo multiplican por seis. Así que
`0x8C050F58` recibe `r4=6*(contador-1)` y `r5=9`; `r4` no es el puntero del
descriptor Maple, aunque el alias del descriptor esté en otra ubicación de la
pila. Ese valor se usa como índice/offset al leer un byte de
`0x8C10D0C0+r4` en `0x8C050F7E–0x8C050F84`.

`0x8C050F58` devuelve un valor de un campo del registro de trabajo
seleccionado, pero `0x8C03AAB6` no conserva `r0` después del `jsr`: limpia los
argumentos de pila y sigue con `0x8C147B58/0x8C147B60`. El vínculo probado es
una llamada que produce/actualiza estado del anillo con código 9, no una
transferencia del puntero retornado a MDSTAR. Falta hallar quién recoge ese
estado y cómo se materializa la lista DMA de respuesta.

El barrido de callers directos de `0x8C050F58` encontró una sola referencia
ejecutable: el literal cargado en `0x8C03AB3C` para ese `jsr`. Al final de la
rutina, `0x8C050F22–0x8C050F32` calcula `obj+0x28+44*r4` y carga el longword
de offset `+24`; ése es el valor que retorna. Como el único caller hallado lo
ignora, ese campo no constituye por sí mismo el puente hacia el descriptor DMA.
El único enlace observable desde el callback sigue siendo el efecto lateral de
las escrituras al anillo/estado.

La secuencia del callback también fija el orden en el código: stores al
descriptor, store a MDSTAR en `0x8C03AB14`, activación de MDAPRO en
`0x8C03AB1E` y solo después llamada al productor `0x8C050F58` en
`0x8C03AB3E`; finalmente copia el contador a `0x8C147B60` en
`0x8C03AB48`. Esto es orden de emisión de instrucciones, no evidencia de
cuándo termina la transferencia ni de que el paquete agregado en esa llamada
quede en la lista que ya se lanzó. Mantenerlo como posible frontera de
pipeline para contrastar cuando se identifique el consumidor, no como
explicación del lag.

### Posición del parser de estado de dispositivo en el flujo de ejecución

El barrido de referencias de llamada da contexto temporal al parser, sin
resolver todavía su relación con gameplay. El único caller directo hallado
para `0x8C052670` es `0x8C03A85A`, dentro de la secuencia de inicialización
`0x8C03A820–0x8C03A878`; ahí se invoca después de `0x8C04F83C` y antes de
`0x8C0224F4`. El parser recorre los cuatro puertos Maple (`0xA1000400`,
`0xA1000800`, `0xA1001400`, `0xA1001800`), valida su condición y para
respuestas aceptadas llama a `0x8C0529D2` y `0x8C052A28`, y deja resultados/
estado en `0x8C1220E0–0x8C122100`.

El helper de comprobación `0x8C05279A` tiene un único caller directo
encontrado, `0x8C03A8C6`, dentro de otra secuencia de inicialización
`0x8C03A8B8–0x8C03A8F0`. Comprueba los flags por puerto y puede volver a
invocar los helpers de preparación sobre las direcciones Maple; no es un
lector demostrado de botones ni un loop de combate. La búsqueda de callers
no prueba que esas rutinas no se alcancen indirectamente por punteros, pero sí
que los callsites directos visibles son de inicialización, no una lectura
por-frame de gameplay. Por ahora, el camino probado termina en el subsistema
de dispositivo/Maple; falta encontrar el puente de callback/copia a la
simulación.

### Dirección de los buffers en `0x8C0529D2/0x8C052A28`

El flujo de argumentos de ambas rutinas apunta a preparación/escritura hacia
el área Maple, no a la entrega de una respuesta al juego. En `0x8C0529D2`,
el llamador pasa a `0x8C03A60C` un puntero de scratch local como `r4` y
`r5 = base_Maple + 0x14` (el llamador conserva la base en `r4` y suma `0x14`
al argumento de destino). En `0x8C052A28`, el patrón es igual salvo que
`r5 = base_Maple + 0x18`. En ambas llamadas `r6=4`; los dos valores
adicionales se ponen en la pila antes del `jsr`.

En el helper `0x8C03A60C`, el bucle de copia lee el longword desde el puntero
guardado del argumento `r4` (`mov.l @r2,r2` en `0x8C03A7B8`) y lo escribe al
puntero de destino guardado desde `r5` (`mov.l r2,@r1` en `0x8C03A7BA`),
avanzando ambos por el stride calculado. Así, los datos copiados van de
scratch a offsets `+0x14/+0x18` de la región Maple; no son bytes de respuesta
copiados desde Maple a un buffer de gameplay. Los valores de retorno de los
wrappers son flags de éxito/condición (`tst r4; movt r0`), no punteros a esos
buffers.

Esto descarta estos dos wrappers como el puente de retorno buscado, pero no
descarta que otra rutina/IRQ reciba la respuesta o la traduzca. El siguiente
corte debe seguir al productor del estado `0x8C1220E0–0x8C122100` y sus
consumidores por flujo de punteros/callback; de forma separada, el anillo
`obj+0xFCC` todavía carece de consumidor probado.

### Puente de callback del subsistema de entrada (puntero dinámico)

Un barrido de referencias al bloque `0x8C147908` encontró un consumidor
distinto del anillo Maple `obj+0xFCC`: `0x8C03B1F8`. Las llamadas que programan
trabajos desde `0x8C03B5B8–0x8C03B968` escriben resultados/función en un array
de registros de 12 bytes mediante `0x8C03BF58`; la base `0x8C147908` se limpia
en la inicialización de `0x8C03ACEE`.

En `0x8C03B1F8`, después de `0x8C05025C` y `0x8C0502E8`, se carga la base
`0x8C147908` y se recorre hasta 48 registros, avanzando 12 bytes por vuelta.
Para cada registro con word no nulo en `+8`, lee los campos `+0` y `+4`,
valida/transforma datos mediante `0x8C03B590`, `0x8C03B544` y `0x8C03B524`,
pone a cero el puntero de callback en `+8` y finalmente ejecuta el puntero
dinámico con `r4=campo+0`, `r5=campo+4`, `r6=resultado de helper` y
`r7=resultado de helper`. Esto sí establece un mecanismo de entrega mediante
callback, pero todavía no identifica qué callback pertenece a lectura de
input de combate.

La ruta `0x8C03BF58` calcula el slot como
`0x8C147908 + 12*(r4 + índice_base)` y guarda `r4` en `+0`, `r6` en `+4` y
`r5` en `+8`; por tanto el último word es el puntero que `0x8C03B1F8` invoca.
Varios wrappers que encapsulan productores Maple llaman a `0x8C03B1F8` tras
completar su operación, lo que hace de este array un candidato concreto al
puente hacia el llamador de nivel superior. No es el anillo `obj+0xFCC`, y
no se ha probado que el callback dinámico lea `obj+4+port*16` o sea el loop de
frame del juego. Siguiente: rastrear qué caller registra el callback para el
trabajo Maple de código 9 y resolver la dirección dinámica guardada en `+8`.

Para el comando `9` sí se localiza el wrapper de registro: `0x8C03C1B0`
llama a `0x8C051DB8` con sus argumentos originales `r4/r5`; si el retorno es
positivo (`cmp/pl` en `0x8C03C1F0`), llama a `0x8C03BF58` con el `r5`
original y el resultado del productor. Por la convención de `0x8C03BF58`,
ese `r5` se guarda en `0x8C147908`+8 y será invocado como callback. Así, el
puntero de callback no lo decide el constructor Maple `0x8C051DB8`: lo
proporciona el llamador de `0x8C03C1B0`.

El barrido de BSR/literales PC-relativos no encontró un caller directo de
`0x8C03C1B0`, ni un word alineado del payload con ese valor como puntero. Por
ello, el llamador parece alcanzarse por tabla/dispatch externo o indirecto;
no es legítimo asignarle un callback concreto aún. El otro caller estático de
`0x8C051DB8`, `0x8C04FF6C`, pertenece al recorrido de registros de trabajo
`obj+0x28+44*i` y pasa `r4`/`r5` derivados de ese registro, pero no llama a
`0x8C03BF58`; no es el registro del callback de `0x8C147908`. Siguiente corte:
resolver cómo se invoca `0x8C03C1B0` (tabla/API indirecta) y seguir el
callable que se entregue en `r5`; en paralelo, conservar como separado el
dispatcher de registros de `0x8C04FF6C`.

El inventario estático generado corrobora el hueco, no lo resuelve:
`call_site_inventory.tsv` marca los callsites internos `0x8C03C1C8`,
`0x8C03C1EA` y `0x8C03C214` como `computed_indirect / no_static_target`.
`function_reachability.tsv` marca el cuerpo como no alcanzado directamente ni
marcado como address-taken por ese análisis; esas columnas no son un conteo de
referencias entrantes y no prueban por sí solas que el cuerpo sea inalcanzable.
Un escaneo literal del payload (alineado y byte a byte) tampoco halló el word
`0x8C03C1B0`. Esto no excluye que un dispatcher/API
externo o código que compute la dirección lo invoque, pero no hay base estática
actual para afirmar cuál. La inferencia segura sobre el callback se limita a
que la API entrega el argumento de entrada `r5` al slot `+8`; sin el caller no
se puede conocer su valor ni seguir su destino concreto. No debe confundirse
con el callback Maple `0x8C03A9E4`, cuyo evento `0x0900` es otra ruta.

Como contraste, se revisó el registro de dispatch genérico en RAM
`0x8C15C250`: sus rutinas indexan registros de 28 bytes. `0x8C05A5E0`
obtiene un callable de `record+12` y salta a él; `0x8C05A612` examina
`record+16` y puede llamarlo indirectamente. `0x8C05A680` inicializa
`record+16` desde su argumento `r5`, pero no tiene caller estático en el
payload. Este mecanismo prueba que el programa usa callbacks de puntero
dinámico, pero el escaneo de palabras y aliases de `0x8C03C1B0` no lo encuentra
en la tabla ni en otro lugar del payload. Por ello no se puede enlazar ese
registro genérico con la entrada `0x8C03C1B0`; llamarlo “el dispatcher de ese
wrapper” sería una hipótesis sin evidencia.

El corte queda limitado por la ausencia de un sitio que materialice esa
dirección o llame al wrapper. La pista verificable más cercana es la familia
de entradas dinámicas cuya dirección se almacena en los slots de
`0x8C15C250`; para resolver el `r5` hace falta localizar el caller externo que
registra el servicio o un artefacto de arranque que contenga esa tabla.

### Procedencia de los punteros en `record+16` de `0x8C15C250`

El barrido completo de referencias PC-relativas a la base RAM encuentra solo
tres sitios: `0x8C05A5E4`, `0x8C05A622` y `0x8C05A68C`. Los dos primeros leen
registros; el tercero corresponde a `0x8C05A680`, el único escritor estático
hallado del campo `record+16`: con `record = 0x8C15C250 + 28*índice`, almacena
el `r5` de entrada en `record+16`, escribe `0` en `+12`, guarda `r6` en `+8`
y marca `+20=1`. El cuerpo no contiene literal del callback ni selección
interna por código Maple: recibe el puntero como parámetro.

`0x8C05A612` lee `record+16` y lo llama indirectamente en `0x8C05A64E`, pero
los únicos sitios encontrados que pasan su propia dirección (`0x8C05A612`) a
un callback son `0x8C05A66A` y `0x8C05A6BE`, como argumento `r7` de
`0x8C03C23C`. Ninguno carga `0x8C03C1B0`. El barrido de BSR/literales y de
palabras alineadas tampoco encontró caller para `0x8C05A680`; por tanto, no
se ve en el payload quién aporta el `r5` que acaba en `record+16`. El
dispatcher genérico da un patrón de llamada indirecta, pero no cierra el
origen del callback del comando Maple `9`.

La revisión de los artefactos del disco no amplía ese caller: `track03.iso`
es el ISO9660 de soporte y su entrada `1ST_READ.BIN` apunta al LBA de
`track04.iso`; el bootstrap y payload ejecutable del port están en track04.
En las referencias estáticas del ejecutable solo queda un punto de entrada de
servicio/API sin caller resoluble. Sin otra imagen de arranque/runtime o
evidencia dinámica no puede recuperarse el valor concreto de `r5` ni
establecerse que su destino lea `obj+4+port*16`.

### Comprobación del bootstrap y de los recursos de arranque

Se siguió el bootstrap de `track04.iso` desde `0x8C010000`, manteniendo la
correspondencia `guest = 0x8C010000 + file_offset`. Antes de transferir el
control, el código deshabilita/ajusta caché e interrupciones, limpia regiones
de RAM y ejecuta tablas de inicialización con callbacks indirectos en
`0x8C010344`, `0x8C010378`, `0x8C0103A8` y `0x8C0103D8`. Después llama a
`0x8C05AA44` (`0x8C010296–0x8C01029A`) y queda en un bucle. El bootstrap
contiene, por tanto, dispatchers indirectos de init, pero las tablas
apuntadas están en `0x8C108B68–0x8C108BF8`; no hay referencia literal a
`0x8C05A680`, `0x8C03C1B0` ni `0x8C15C250` en el bootstrap inspeccionado.

La raíz de `track01.iso` solo enumera `ABSTRACT.TXT`, `BIBLIOGR.TXT` y
`COPYRIGH.TXT`. La raíz ISO9660 de `track03.iso`, ajustada por su LBA de
inicio 45000, enumera `0GDTEX.PVR` y `1ST_READ.BIN` (extent local 405000,
1,189,920 bytes). Se escanearon `track01.iso` y `track03.iso` para los
punteros `0x8C03C1B0`, sus aliases habituales, `0x8C05A680` y
`0x8C15C250`: cero coincidencias en ambos. Así, las pistas de soporte no
aportan una tabla/caller alternativo; el ejecutable ejecutado sigue siendo el
payload de track04. Este resultado no descarta que una rutina del juego
construya esos registros en runtime, pero sí cierra la búsqueda de un
caller/puntero guardado en los recursos de arranque presentes en la GDI.

### Recorrido de init desde `0x8C05AA44` y tablas de arranque

En `0x8C05AA44` se llaman primero `0x8C05AC40` y `0x8C05AC6E`.
`0x8C05AC40` delega en `0x8C05A8FC`; esta prepara memoria/estado gráfico y
acaba llamando a `0x8C05AA20`, que invoca el dispatcher `0x8C010374`.
Ese dispatcher recorre dos rangos cuyos límites vienen de `0x8C108B9C/
0x8C108BA0` y `0x8C108BAC/0x8C108BB0`. En la imagen, el primer rango está
vacío (`[0x8C126CA4,0x8C126CA4)`); el segundo tiene una entrada:
`0x8C132800 -> 0x8C05D0D0`. Por separado, `0x8C05AA2E` invoca
`0x8C0103D8`; sus rangos de `0x8C108BA4/0x8C108BA8` y
`0x8C108BB4/0x8C108BB8` también están vacíos.

La rutina de init hallada en la tabla, `0x8C05D0D0`, llena el campo `+8` de
registros en `0x8C126DF8–0x8C127188` con direcciones consecutivas de
`0x8C10FF50–0x8C1102E0` (stride `0x10`). No escribe ni referencia
`0x8C15C250`, ni carga `0x8C05A680`/`0x8C03C1B0`; por su efecto observado no
es el registrador de `record+16` que se busca.

`0x8C05AC6E` inicializa varios globals `0x8C1890FC–0x8C18910C` a cero,
consulta configuración mediante `0x8C010CEE/0x8C0F627E` y prepara recursos
en esos globals, incluyendo llamadas a `0x8C02193A` y servicios posteriores.
El flujo estático visible en esta función tampoco referencia la base
`0x8C15C250` ni `0x8C05A680`; por tanto, ni el callback de tabla de arranque
encontrado ni esta inicialización explican el `r5` que llega a
`record+16`. La búsqueda de referencias a la base sigue dando solo
`0x8C05A5E4`, `0x8C05A622` y `0x8C05A68C`.

El siguiente paso verificable deja de ser el bootstrap: seguir las llamadas
de servicios desde `0x8C05AC6E` (en particular los allocators/registradores
que reciben los buffers de `0x8C1890FC–0x8C18910C`) y rastrear sus tablas de
callbacks/funciones indirectas. No atribuirlas al input Maple hasta encontrar
una transferencia de puntero o un acceso al estado de puerto; el consumidor
de `obj+0xFCC` sigue siendo otra ruta pendiente.

### Servicios alcanzados desde `0x8C05AC6E`

La primera llamada, `0x8C010CEE`, no registra un callback en los globals
investigados: consulta el byte de `0xA05F689C`, y en la rama de inicialización
invoca un puntero cargado desde `0x8C1164C8`, ejecuta `0x8C02700E` y pone a
cero `0x8C1164CC/0x8C1164D0`. `0x8C0F627E` llama a `0x8C02260C` y convierte
sus resultados `0` o `3` en un booleano; ese resultado decide la rama de
configuración, no un destino callback.

La ruta de recursos solicita asignaciones con `0x8C02193A` (entre otros,
tamaños `0x10000`, `0xBB80` y `0x13880`) y guarda los retornos en
`0x8C1890FC–0x8C18910C`; luego los pasa a configuradores como
`0x8C01324C`, `0x8C0146B0`, `0x8C0F2E88` y `0x8C01304C`. El dispatcher de
asignación `0x8C02193A` obtiene su destino mediante
`*(*(0x8C135184))`; la propia tabla está fuera del payload cargado de
track04, así que el destino final de ese servicio no se recupera de la GDI.
El camino de limpieza `0x8C05AF20` vuelve a recorrer los globals y entrega
cualquier puntero no nulo a `0x8C021A08`, cuyo destino también es indirecto
por la misma tabla de servicio.

En el código estático de estas rutas no hay referencia a `0x8C15C250`,
`0x8C05A680`, `0x8C03C1B0` ni a `0x8C1220E0–0x8C122100`. Los globals se
comportan como handles/buffers de servicios de inicialización y limpieza;
no hay evidencia de que sean buffers de estado Maple. La tabla runtime
`0x8C135184` es el nuevo límite de esta rama: para resolver los destinos de
asignación/liberación hace falta estado runtime o una imagen que aporte esa
tabla. Este límite no equivale a bloqueo del análisis de la ruta Maple
principal, que debe seguirse por separado junto al anillo `obj+0xFCC`.

### Alcance del barrido de referencias a estados de puerto

Un barrido de los `mov.l` PC-relativos del payload buscando los literales de
`0x8C1220E0–0x8C122100` encontró referencias solo en el bloque `0x8C052678–
0x8C0528C2`, que contiene el servicio y la limpieza de los cuatro puertos.
Las referencias a las cuatro áreas `0xA1000400`, `0xA1000800`, `0xA1001400` y
`0xA1001800` también se concentran en ese bloque.

No apareció un consumidor de gameplay por referencia literal directa a esos
estados o direcciones. **Esto no prueba que no exista**: puede recibir punteros,
leer una copia en otra región o acceder por callback/tabla. La búsqueda solo
cubre los literales `mov.l` reconocibles; no es un análisis completo de alias ni
de flujo de datos. El siguiente paso es seguir la construcción y copia de los
paquetes en `0x8C0529D2`/`0x8C052A28` y resolver qué callback entrega su resultado
al código de juego.

### Comparación con el payload Atomiswave

Se compararon `track04.iso` y
`recomp/games/kofxi/extracted/kofxi_payload.bin` en los rangos relativos a la
carga que contienen las rutinas de Maple y los helpers de copia. Los bytes son
idénticos en:

| Offset de archivo / guest | Rango comparado |
|---|---:|
| `file+0x4264E` / `0x8C05264E` | `0x40` bytes |
| `file+0x42670` / `0x8C052670` | `0x130` bytes |
| `file+0x4279A` / `0x8C05279A` | `0x90` bytes |
| `file+0x429D2` / `0x8C0529D2` | `0x70` bytes |
| `file+0x42A28` / `0x8C052A28` | `0x70` bytes |
| `file+0x3A60C` / `0x8C03A60C` | `0x180` bytes |
| `file+0x3A4A0` / `0x8C03A4A0` | `0x180` bytes |

Esto hace plausible que la misma capa de bajo nivel exista en AW y en el port,
pero **no** descarta que la ruta del consumidor use otra dirección o un buffer
intermedio. En particular, todavía no está resuelto el sentido/propósito de los
argumentos que `0x8C0529D2` y `0x8C052A28` pasan al helper `0x8C03A60C`, ni si
su resultado se conserva en una estructura que lee el juego. La hipótesis de
“copia a otra dirección consumida por gameplay” sigue abierta; el siguiente
trabajo es seguir esos argumentos y sus callers, no inferir el destino a partir
de las referencias literales al estado de puerto.

### Trazado de `0x8C38C6D4–0x8C38C6D8` hasta sus copias

El repaso de referencias PC-relativas permite precisar el papel inmediato de
`0x8C0F91BC`: recibe en `r4` un puntero de salida y copia, byte por byte, los
cinco globals consecutivos `0x8C38C6D4–0x8C38C6D8` a offsets `0–4` de ese
buffer. No devuelve un puntero a una estructura fija ni copia directamente a las
palabras de gameplay de `0x8C374208`/`0x8C375A08`.

Hay callers que pasan un buffer temporal en stack. Un caso verificable es
`0x8C0D9F10`: pasa `r15` a `0x8C0F91BC`; luego copia los bytes de offsets `+2`,
`+1` y `+4` de ese temporal a `0x8C369E14`, `0x8C369E15` y `0x8C369E16`,
respectivamente. En el mismo bloque copia valores de `0x8C189129`,
`0x8C18912B` y `0x8C18912D` a `0x8C369E10`, `0x8C369E17` y `0x8C369E18`.
Su caller directo hallado en `0x8C05B2C2` encadena más helpers, pero la
inspección local no prueba que sea el ciclo de combate ni con qué cadencia corra.

El bloque `0x8C0F8D08` referencia esos mismos cinco bytes como índices/valores
de un procesamiento con tablas y llamadas indirectas. Se observa lectura de
los globals y llamadas a helpers que reciben registros/valores derivados; no
aparecen stores directos a esos cinco bytes en los bloques inspeccionados. La
ruta de escritura efectiva puede estar dentro de los callbacks/helpers o en otra
interfaz, por lo que queda pendiente resolverla.

### Reclasificación: `0x8C369E14–0x8C369E16` pertenece a GAME SETTINGS

La lectura cruzada de
`test-menu-vsmode-network-2026-11-11.md`
resuelve una ambigüedad importante: `0x8C0D9F10` es el aplicador de valores de
GAME SETTINGS y copia datos a un bloque de ejecución en `0x8C369E10..19`.
Por tanto, el buffer temporal de `0x8C0F91BC` en ese caller **no debe tratarse
como una muestra de input de combate**. Los campos `+14..+16` se escriben
directamente desde los bytes `+2`, `+1`, `+4` del resultado; su significado
individual todavía no está asignado, pero pertenecen a ese flujo de ajustes.
Esto corrige la prioridad interpretativa de la sección anterior: el enlace
confirmado es una copia en el flujo de configuración, no una copia comprobada
del estado de mando.

Sí se encontró un consumidor estático verificable de `0x8C369E14`, pero es de
presentación de opciones: en `0x8C063228..0x8C063260`, cuando el selector local
vale `14`, se lee `0x8C369E14`; los valores `0`, `1` y `2` seleccionan IDs de
texto (`+67` o `107`) antes de saltar al renderer indirecto. Esto prueba que
ese byte llega al código de UI, no que llegue a la simulación de combate.
Las otras referencias PC-relativas incluyen bloques de UI/menú y lógica de
tablas, pero no se ha establecido un consumidor de gameplay de
`0x8C369E14–0x8C369E16`.

### Límite del seguimiento de callbacks en `0x8C0F8D08`

`0x8C0F8D08` no tiene referencia PC-relativa entrante hallada como punto de
entrada; el bloque empieza dentro de la secuencia que arranca en `0x8C0F8D04`.
La secuencia pasa descriptores de `0x8C113DE0/0x8C113DF4` y otros registros a
`0x8C0F8E74`, que itera las entradas y llama helpers por direcciones cargadas
desde literal pools, pasándoles campos/valores obtenidos de cada descriptor.
Luego llama al getter `0x8C0F525C`, que devuelve el global
`0x8C38C340`, y prueba flags del objeto retornado. Si el flag está activo,
actualiza un contador/estado y llama `0x8C0F920C`; si no, limpia el contador.
Las referencias a `0x8C113DF0`, `0x8C113E54`, etc. apuntan a datos de descriptor,
no permiten nombrar por sí solas los métodos ni establecer relación con Maple.

Este seguimiento acota la ruta a un dispatcher de descriptores/estado con
helpers, pero no demuestra que sea el driver Maple ni el lector de botones.
Las rutinas directas de request/condition Maple previamente comparadas siguen
siendo otro subsistema. Los literales exactos `0x8C374208` y `0x8C375A08` no
aparecen como dword ni como destino reconocible de `mov.l` PC-relativo en el
GDI ni en el payload AW; la ausencia no descarta accesos indirectos.

**Resultado y límite:** se halló una copia indirecta y un consumidor downstream
de uno de sus campos, pero el consumidor probado es UI/configuración. No se ha
encontrado aún el paso desde respuesta Maple a las palabras activas de gameplay,
ni el loop de frame/punto de consumo. La comparación byte a byte previa no se
repitió en esta pasada; tampoco hubo ejecución ni medición dinámica.
