# Input lag AW frente a DC bajo Flycast (2026-11-22)

**Alcance:** prueba de hipótesis, no medición del port real. El
[plan](../../plans/plan-input-lag-dreamcast.md) exige hardware real para la cifra
principal; este informe solo dice si el *software* del port añade frames de
retraso cuando ambos corren en el mismo emulador. No cierra ningún P ni C.

## Receta

- Flycast.app (macOS), Dynarec activo, mismo Mac, misma ventana y captura.
- AW: `atomiswave/kofxi.zip` (savestate `kofxi.state`). DC: GDI
  `atomiswave/dc-loader-gdi-madgear/King of Fighters XI.gdi` (savestate
  `King of Fighters XI.state`). Ambos savestates en versus, P1 (Ash) en reposo,
  cargados a mano por el usuario. Escenario y rival distintos.
- Entrada: tecla W (en DC se remapeó el teclado a W para saltar; con el mapeo
  por defecto «arriba» es la flecha), 120 ms, intervalos aleatorios de 2,4 a
  3,1 s, vía `CGEvent` (`key.swift`) con la hora de epoch del keydown.
- Captura: `ffmpeg` avfoundation a 60 fps con `-use_wallclock_as_timestamps`,
  recorte de 650×1080 px sobre P1, escala a 104×173 en gris.
- Detección: primer fotograma tras la pulsación cuya diferencia media con el
  anterior supera max(6; 2,5 × máximo de los 0,7 s previos).
- Scripts: `scripts/kofxi/input_lag_flycast/` (`run.sh`, `key.swift`, `an2.py`).
- Para lanzar sin esperar al depurador se cambió `Debug.GDBWaitForConnection`
  a `no` en `emu.cfg` durante la prueba; se restauró desde copia.

## Resultados (14 saltos por plataforma, ms)

| | mediana | p10 | p90 | mín | máx |
|---|---|---|---|---|---|
| AW | 185 | 172 | 194 | 160 | 210 |
| DC | 185 | 170 | 190 | 164 | 197 |

Series: AW `183 189 191 193 204 182 184 172 186 160 194 210 176 183`;
DC `164 189 189 177 177 170 197 190 187 177 188 179 197 184`.
Una primera tanda del AW con otro recorte y criterio dio mediana 193 (n=14);
no es comparable y se descarta.

## Lectura

Diferencia de medianas: 0 ms; un frame son 16,7 ms. En este escenario el código
del port no añade frames de retraso respecto a AW bajo Flycast. Los 185 ms
incluyen teclado, ventana, captura y la fase previa al salto; solo sirven para
comparar.

## Límites

- Solo 14 por plataforma (el plan pide ≥30), sin alternar AW/DC entre tandas.
- Escenario y rival distintos; jitter de captura de ~±13 ms.
- Flycast no modela la cadencia real de Maple, ni el vsync/vídeo de la consola,
  ni el mando físico. El lag percibido puede estar ahí; sigue pendiente la
  medición en hardware real con cámara de alta velocidad.
- Una primera tanda DC con la tecla equivocada (W con el mapeo por defecto)
  se descartó: medía ruido del fondo.
