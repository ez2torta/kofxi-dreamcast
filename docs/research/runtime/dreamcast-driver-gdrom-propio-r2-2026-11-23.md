# Dreamcast: driver de GD-ROM propio (R2), camino experimental aparte

**Fecha:** 2026-11-23. **Plan:** [driver de GD-ROM propio](../../plans/plan-driver-gdrom-propio-dreamcast.md). **Estado:** implementado y probado **solo en el PC**; **sin probar en consola** (R4 pendiente).
**Contrato:** [informe](dreamcast-driver-gdrom-contrato-2026-11-23.md). **Banco:** [R3](dreamcast-driver-gdrom-banco-r3-2026-11-23.md).

## Qué es y cómo se usa
`dreamcast/gdi-from-rom/gdrom_driver.S` sustituye las tres zonas de megavolt del driver (`0x8C03E412`, `0x8C03F12A`, `0x8C03F21A`); `own_driver.py` arma el `track04` aplicando **todas las demás zonas de megavolt** y estas.
Es un camino **aparte y opt-in**; el predeterminado sigue siendo el **antiguo** (megavolt completo):

```sh
source tools/kos/environ.sh
make dc-gdi                                              # camino antiguo (predeterminado)
make dc-gdi DC_DRIVER=own DC_OUT=build/gdi-kofxi-own     # driver propio, EXPERIMENTAL
```
Comprobado: el camino antiguo genera un GDI **byte a byte idéntico** al de antes de este cambio (los cinco archivos); el propio difiere solo en 680 bytes de `track04` (las zonas del driver), con los tracks 1 a 3 iguales.

## Qué contiene
| Rutina | Dirección | Notas |
|---|---|---|
| `init(r4, r5)` | `0x8C03E410` | mismos efectos de estado que la referencia (estructura `0x8C148130`, ranuras `0x8C148160`, registro del despachador `0x900/0x8C03E69A/0x50`, init + comando INIT del BIOS, bandera `0x12345678`, NVRAM de `0x3000` B a `0x8C004000`); `−10`, `−3`, `−4` |
| `reset()` | `0x8C03E510` | reinicia la unidad; `0x8C03F364` (`dma_abort` del juego) salta aquí |
| `wrap(dest, record, n)` | `0x8C03F12A` | records de 64 B → `read` |
| `poll()` | `0x8C03F150` | `0x8C03F374` (`dma_abort_if_idle`) salta aquí; vive en la parte muerta de la función de wrap original (sin referencias externas, verificado) |
| `read(dest, flag, off, len)` | `0x8C03F218` | calcula el sector con el mapa de la adenda 1, purga caché fuera de P2/P4, pide `DMAREAD_STREAM`, espera el streaming y lanza la transferencia; no espera su fin |

Misma interfaz del BIOS que la referencia (vector `0x8C0000C0`, `r7` = función, `r6` sin tocar), porque esa ya funciona en consola.

## Diferencias deliberadas con la referencia
1. Lee **exactamente `ceil(largo/2048)` sectores**; la referencia lee uno de más (ver banco R3).
2. Un **fallo del BIOS** (pedido rechazado o estado inesperado) devuelve `−4` y deja la bandera de DMA en 0; la referencia quedaría en un bucle infinito.
3. `wrap` **enmascara el record a 16 bits** (el registro del hardware original era de 16 bits).

## Pruebas (PC)
- `test_own_driver.py` (18): el mismo contrato corre sobre **ambos** drivers (mapa de sectores en 7 casos, errores, purga de caché, `poll`, `dma_abort`, `wrap`, `init` con **estado de RAM idéntico**: estructura, ranuras, NVRAM, argumentos del registro), más las diferencias deliberadas, que solo el propio debe cumplir, y comprobaciones de diseño: solo cambian las zonas del driver, `0x8C03E560..0x8C03E676` queda a cero (capa de cheats), cada rutina cabe en su ventana.
- **Mutaciones:** se introdujeron cuatro errores a propósito en copias del driver (sumar 35 en vez de 34, cambiar la base `0xB18A`, cambiar el código de error de `init`…); las pruebas fallaron en cada caso. Una de ellas reveló que faltaba probar el rechazo de `init` por el BIOS, y se añadió esa prueba.
- La imagen con el driver propio pasa `test_layer.py` (23 pruebas, incluyendo la ejecución del código real del juego) y `apply_layer` del loader (con todos los cheats y con Mad Gear).

## Qué NO está probado
- **Nada en consola ni en Flycast.** El BIOS falso se basa en KOS y en el comportamiento que la referencia necesita; el BIOS real puede comportarse distinto.
- **Tiempos:** no hay medición. El driver propio hace lo mismo que la referencia en el camino de lectura (mismo número de llamadas al BIOS por lectura, menos un sector), pero no se midió ni se sabe si cambia la velocidad de carga.
- **Plazos de los loaders** (proporcionales al tamaño; ver adenda 4): no se comprobó que se respeten en hardware.
- La **independencia de licencia** es parcial: es una reimplementación del contrato, **no clean-room** (ya se había visto el desensamblado de megavolt), y el resto de la conversión (28−3 zonas) sigue siendo la de megavolt.

## Prueba en consola sugerida (R4)
Cargar `build/gdi-kofxi-own` en GDEMU y comprobar, en orden: (1) arranca hasta el menú del loader; (2) llega a la pantalla de título y al menú del juego; (3) entra a un combate; (4) las cargas entre combates; (5) si se cuelga, anotar en qué pantalla. Ante cualquier fallo, volver al camino antiguo (`make dc-gdi`), que no cambió.
