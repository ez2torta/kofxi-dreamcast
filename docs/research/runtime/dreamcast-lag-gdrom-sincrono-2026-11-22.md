# Lag del port Dreamcast frente a Atomiswave: qué cambió de verdad (2026-11-22)

Pregunta del usuario: por qué el port tiene más lag que Atomiswave; hipótesis: los «forwarders» de Maple y alguna otra cosa.
Método: comparación palabra a palabra de `track04` (Mad Gear, capa de botones y rematch revertidos en la zona de ceros) con el payload de Atomiswave
(`recomp/games/kofxi/extracted/kofxi_payload.bin`), desensamblado con `sh-elf-objdump -D -b binary -m sh4 --endian=little`, y un arranque en dream-recomp.
**Todo es análisis estático salvo el arranque del recomp; no hay medición de latencia en hardware.**

## 1. Maple no es lo que cambió

- Los bloques de bajo nivel de Maple son byte a byte idénticos al original (ya lo recogía el [estudio estático](dreamcast-input-lag-static-2026-11-15.md)).
  Atomiswave también lee los mandos por Maple (`recomp/devices/aw_pad.*`), así que la arquitectura de lectura es la misma.
- Lo único de entrada que el port reescribió es el final del parser (`0x8C021288..0x8C0212F6`): conserva la conversión de los gatillos analógicos a botones y
  **retorna antes** de procesar los ejes analógicos que el original guardaba en `struct+24..30`. Es más corto que el original, no más largo.
- Mi capa de botones añade unas 40 instrucciones por llamada del gancho (microsegundos); no es un factor.
- No hay «forwarders» en el sentido de capas extra de reenvío: las rutinas de la placa (JVS, flash `0xA0000555/2AA`, sincronización) se sustituyeron por `nop`/`rts`,
  lo que **quita** trabajo.

## 2. Lo que sí es nuevo: lectura de disco bloqueante

El original lee los datos del cartucho con un DMA del bus G1. En el port esas rutinas se reescribieron sobre los syscalls de GD-ROM de la BIOS (vector `0x8C0000C0`):

| Dirección | Original (AW) | Port (DC) |
|---|---|---|
| `0x8C03E412` | init del cartucho con registros G1 | init por BIOS; termina en un bucle `poll (0x8C03F2F8) ... cmp/eq #0 / bt` |
| `0x8C03F218` (lectura) | valida, bucle corto de 36 vueltas (espera de ROM), arranca el DMA y retorna | pide a la BIOS el comando `0x1C` (DMA_READ_REQ) y **espera en un bucle** (`EXEC_SERVER` + `GET_CMD_STAT` hasta estado 3) antes de pedir la transferencia (`REQ_DMA_TRANS`) |
| `0x8C03F12A` | — | envoltorio que convierte tamaños a sectores y salta a `0x8C03F218`; llamado por `bsr` desde `0x8C03EF7A` y `0x8C03F4D6` |

Consecuencia: **cada lectura de datos bloquea el bucle del juego hasta que la unidad (o GDEMU) acepta el comando**, y después se vuelve a esperar con otro sondeo
(`0x8C03F2F8`). El original hace lo mismo sin dormir en la BIOS. Si el juego pide datos durante el combate, cada petición cuesta tiempo de unidad dentro del frame.
Eso produciría tirones o frames largos más que un retraso constante de entrada, y se vería como lag.

También cambian unos pocos sitios que no son lag: `0x8C0D58B6/D5926` y las rutinas de flash (`0x8C0FBBD8…`) quedan como `nop`/`rts`; `0x8C05A95A` pierde un `jsr`;
cuatro comparaciones (`0x8C03EFB6`, `F542`, `F880`, `FB56`) pasan a `clrt`; tres literales `0xA0200000 -> 0xAC004000`.

## 3. Arranque en dream-recomp

dream-recomp modela GD-ROM, Maple y PVR. Receta (en scratchpad, **no versionada**): copia del submódulo con los parches `0001` (sin renderer), `0006` y `0027` (emisor);
un `kofxi_dc.toml` con `binary = 1ST_READ.BIN` del port (primeros 1 189 920 B de `track04`), `load/link/entry = 0x8C010000`, `[disc] image = ...gdi`;
CMake propio con `dream_add_game`. Sin el parche `0027` el traductor se cuelga en `0x8C0A9D9C` (el cuelgue ya documentado). Compila en unos minutos.

Resultado con `--max-frames 300 --rtc-seed 1`: el port arranca, **0 destinos sin traducir**, 6 accesos sin mapear en el primer frame
(`0xA0600000`, `0xA1000400…`) y después el juego se queda en `0x8C03F2BA`, dentro del bucle de espera de lectura:
**3 260 921 syscalls de GD-ROM, 0 sectores leídos, `gdrom.unknown_cmd=1`**. El HLE de la BIOS del recomp solo implementa el camino de lectura estilo Katana
(`CMD_DMAREAD`/`CMD_PIOREAD`); el comando `0x1C` del port lo rechaza y el juego no avanza. Esto confirma por ejecución que el port espera en bucle sobre la BIOS en cada lectura,
pero **no mide cuánto ni con qué frecuencia** porque nunca sale de ese primer bucle.

## 4. Lo que no se sabe

- Cuántas lecturas por frame hace el juego durante el combate. El repo no tiene ese contador (`plan-rematch-rapido.md` lo pide como E2).
- Cuánto tarda cada una en GDEMU o en una unidad real.
- Si hay más causas (salida de vídeo, filtros del televisor, 480i/VGA): no se han examinado.
- La hipótesis de Maple del usuario no se sostiene con este análisis, pero es una comparación de código, no una medición.

## 5. Siguiente experimento propuesto

1. Añadir un contador de lecturas DMA por frame al dispositivo de cartucho del recomp de Atomiswave (`recomp/devices/g1_dma.cpp`): la misma carga que el port convertiría en esperas.
2. Implementar en la copia del HLE de dream-recomp el comando `0x1C` y las funciones 6/7, para que el port avance y contar esperas por frame.
3. Validar con captura pasiva en hardware (ver [plan](../../plans/plan-input-lag-dreamcast.md)).
