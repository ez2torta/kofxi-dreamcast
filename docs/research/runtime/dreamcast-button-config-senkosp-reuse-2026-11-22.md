# Button config al inicio del port Dreamcast: factibilidad y reutilización de senkosp2dreamcast

**Fecha:** 2026-11-22
**Alcance:** estudio estático. Se leyó `senkosp2dreamcast` (clon local, commit
`098b8ef`) y su submódulo `kit/` (`naomi-dc-port-kit`, commit `d42e228`), y se
desensambló `King of Fighters XI GDI/track04.iso` contra
`recomp/games/kofxi/extracted/kofxi_payload.bin`. No se ejecutó nada y no se
modificó el GDI. Ninguna cifra de este informe es medida en runtime.
**Relación:** extiende el
[estudio estático de input lag](dreamcast-input-lag-static-2026-11-15.md) y el
análisis del GDI. Frente lateral del port
Dreamcast; no cierra ningún paquete P ni C.

## Pregunta

Una sugerencia pide una pantalla de configuración de botones al inicio del
port. ¿Es razonable, y qué de senkosp2dreamcast sirve para hacerla?

**Respuesta corta:** sí es razonable y es más simple que en senkosp, porque
KOF XI ya habla Maple por sí mismo. Falta resolver una contradicción sobre el
mapeo base (ver «Abierto»).

## Cómo lo hace senkosp

Dos piezas separadas:

1. Un loader previo (`loader/main.c`, `1ST_READ.BIN`) con el menú. Deja la
   elección en `SHIM_STATE` (8 palabras en RAM) y salta al juego con
   `handoff` (`kit/loader/handoff.S`).
2. Un shim dentro del juego (`shims/src/main.c`, `kit/shims/src/jvs.c`) que en
   cada frame lee el mando DC (`maple_getcond`) y traduce cada botón a un bit
   JVS con una palabra de 6 nibbles por puerto y clase (mando o stick,
   detectada por capacidades: sin ejes analógicos = stick).

senkosp necesita el shim porque emula BIOS Naomi, cart GD y JVS.

## Ruta de input de KOF XI en el GDI

AW usa JAMMA para la moneda, pero los jugadores entran por Maple: puertos A y
B, función `0x01000000`, capacidades `0xFF663F00`, `u16` de botones activo en
bajo y 6 ejes (fase 2 §3,
`recomp/devices/aw_pad.cpp`). La moneda se lee de `0xA0600280` (`0x8C0F4C24`).
Un mando DC real entra sin traducción de hardware, por eso el port solo
necesitó unos 31 rangos de parche (~1.2 KB).

La función `0x8C021170` del port (offsets de `track04.iso` + `0x8C010000`)
parsea la respuesta Maple por puerto (`r6` = puerto; indexa `0x8C135152+r6`):

- `0x8C021184..0x8C021194`: arma `0xFFFF0000 | botones` leyendo `resp+8`.
- `0x8C021196..0x8C021270`: gatillos analógicos con histéresis; umbrales en
  `0x8C135150` (`0xC0`) y `0x8C135151` (`0xA0`).
- `0x8C021288..0x8C0212C6`: stick analógico a direcciones con umbrales `0x30`
  y `0xD0`.

Diferencias del port con el ROM original, en esta función:

| Sitio | Original | Port | Efecto |
|---|---|---|---|
| `0x8C0211E0`, `0x8C021248`, `0x8C021250` (literales) | `0xFFFDFFFF` (bit 17), `0xFFFDFFFF` (bit 17), `0xFFFEFFFF` (bit 16): bits altos virtuales | `0xFFFFFFFE` (bit 0) en los tres | Gatillos L y R activan el bit 0 = DC C = E/blowback (el «L=SP» del readme) |
| `0x8C021288` (75 B) y `0x8C0212EC` (16 B) | código original distinto | conversión stick → direcciones | Stick analógico funciona como d-pad |

Otras regiones parcheadas (`0x8C03E412`, `0x8C03F12A`, `0x8C03F21A`) son el
acceso al disco por el cart, y `0x8C0D58B6`, `0x8C0D5926`, `0x8C0FBBxx` y
`0x8C0FBDxx` son nops de hardware y flash. No son input.

Consecuencia para sticks: E (bit 0) solo se alcanza por los gatillos o por el
botón DC C. Un stick sin gatillos depende de C.

## Reutilización estimada

| Pieza de senkosp / kit | Líneas | Uso |
|---|---:|---|
| `kit/loader/menu.c` | 371 | Reutilizable: motor del menú |
| `kit/loader/ctl_lib.c/.h` | 62 / 39 | Reutilizable tal cual: layouts stock, personalizados, fork, borrado, empaquetado en nibbles, con tests |
| `kit/loader/handoff.S` | 58 | Reutilizable: salto relocado al juego |
| `kit/scripts/gen_menu_assets.py` + `menu_def.py` propio | 817 | Reutilizable con definición propia (el menú no tiene texto en runtime, todo son sprites) |
| `pad_diagram`, `stick_diagram` (svg/png) | | Reutilizable: arte genérico DC |
| `kit/shims/src/jvs.c` | 250 | Solo el patrón (clase por capacidades, nibbles); la parte JVS no |
| `gd*.c`, `mie_blobs`, `parse_cartlog`, `patchgen`, BIOS, snapshot | miles | No: emulación de Naomi |
| `make_gdi.py`, `make_cdi.py` | 410 / 236 | Probablemente no: asumen el layout de senkosp |

Unas 1.4k líneas reutilizables. Lo nuevo: `loader/main.c` propio (el de
senkosp tiene 632 líneas, casi todas de staging Naomi), `menu_def.py` con las
funciones LP, HP, LK, HK, E y NONE, un stub de ~20 instrucciones y el mastering
del GDI.

## Diseño propuesto

1. Loader como `1ST_READ.BIN` con el menú; carga el juego (1,189,920 B) y salta
   con `handoff`.
2. Gancho en `0x8C02118E` (u16 de botones ya armado, antes de gatillos y
   stick). Llama a un stub en RAM libre fuera de la imagen del juego, con
   tabla de remapeo por puerto (`r6`) y por clase. El loader parchea el
   gancho en RAM antes del salto, sin tocar el disco.
3. Sin shim persistente de Maple.

## Hallazgo posterior: el juego ya trae «BUTTON SETTINGS» (22-nov, estático)

El ROM contiene su propio menú de asignación, en el payload original y en el
del port (las regiones de datos no difieren):

- Cadenas en `0x8C10FDC4`: `BUTTON SETTINGS`, `RETURN TO FACTORY SETTINGS`,
  `A/LIGHT PUNCH`, `B/LIGHT KICK`, `C/STRONG PUNCH`, `D/STRONG KICK`,
  `E/SPECIAL ATTACK`, `SAVE&EXIT`, y las opciones `SHOT 1` a `SHOT 5`
  (`0x8C10FE78..`).
- Tabla de ítems del menú desde `0x8C10F834` (entradas de 16 bytes: puntero a
  cadena, flags, color `0xFFC0C0C0`, posición) y cinco listas de 5 `SHOT n`
  (`0x8C10F8A8`, `0x8C10F8FC`, `0x8C10F950`, `0x8C10F9A4`, `0x8C10F9F8`).
- Es el menú de ajustes de servicio (cadenas `sx_ConfigMenu`, `GAME SETTINGS`
  en `0x8C114BE0`), no una pantalla de arranque.

Lectura consistente con los datos: cada función del juego (A..E) se asigna a un
«SHOT n» físico. La lista del `readme.txt` del GDI (X=A (LP), A=B (LK), Y=C
(HP), B=D (HK), L=SP) sería entonces la asignación que el autor recomienda
poner **en ese menú**, y no un parche de código. Eso explica por qué ningún
rango parcheado la implementa. **Es una hipótesis**: no localicé la variable de
almacenamiento ni los valores por defecto. El punto de entrada de los ítems no
tiene referencias directas en el código, y el aplicador de GAME SETTINGS
`0x8C0D9F10` solo copia `0x8C369E10..17`, no la asignación de botones.

Consecuencias para el diseño:

1. Una pantalla de config previa ya no es la única vía: el cambio puede
   consistir en fijar los **valores por defecto** de esa asignación, sin stub
   ni gancho, si los defaults están en datos del ejecutable.
2. El valor del menú previo sería: acceso sin TEST, presets de stick y de mando,
   y que sobreviva si el port no persiste la flash (las escrituras de flash están
   anuladas en `0x8C0FBBD8`, `0x8C0FBC5E`, `0x8C0FBD72`, `0x8C0FBDAC`,
   `0x8C0FBE2C`). Esto último está sin comprobar.
3. El stub de `0x8C02118E` queda como plan B para layouts por clase de
   dispositivo (mando contra stick), que el menú del juego no distingue.

## Capa externa v1 (22-nov)

Por indicación del usuario no se toca TEST: el save trae la config inicial y el
ejecutable convierte los botones por Maple. Se implementó solo la capa externa
en [`dreamcast/button-layer/`](../../../dreamcast/button-layer/README.md): un
gancho de 6 bytes en `0x8C021190` que salta a un stub de ~48 B en `0x8C03E560`
(relleno de 286 ceros sin referencias) con 4 tablas de remapeo por puerto.
Verificado con 9 pruebas: el stub, ejecutado en un intérprete SH-4 mínimo sobre
el código ya parcheado, coincide con el modelo en todos los casos probados, y
capstone desensambla el parche con las instrucciones esperadas. Sin pruebas en
emulador ni hardware. Supuesto abierto: la salida usa la asignación del readme
(X=LP, A=LK, Y=HP, B=HK); falta confirmarla con el save.

## Límite de la traza

No se pudo hacer una traza de runtime del port. El recomp ejecuta el payload
original de `fmem1`, no `track04.iso`, así que su traza (`KOFXI_INPUT_TRACE`)
no ejercita el código del port. No hay emulador de Dreamcast ni BIOS DC en este
host, y el disco está al 99 % (5.8 GB libres), por debajo de lo que el plan
maestro permite para builds grandes. Lo anterior es análisis estático.

## Abierto

- **Mapeo base.** `docs/specs/botones.md` (nativo): lp=DC A, hp=DC B, lk=DC X,
  hk=DC Y, E=DC C. El `readme.txt` del GDI: X=LP, A=LK, Y=HP, B=HK, L=E. Ningún
  parche del port lo implementa; la hipótesis más probable es que sea la
  asignación recomendada en el BUTTON SETTINGS del juego (sección anterior).
  Falta confirmar dónde se guarda y cuáles son los valores por defecto.
- **Disco.** `track03` solo trae `0GDTEX.PVR` y la entrada `1ST_READ.BIN`
  (LBA 450000). Dónde van loader y juego está sin decidir.
- **Toolchain.** No hay `sh-elf-gcc` ni KOS en este host. El kit exige KOS
  `705c8629` y GCC 15.2.0.
- **Sin validación runtime**, ni en recomp ni en hardware.

## Estimación [E]

Prototipo mínimo (2 o 3 presets más el stub): pocos días con toolchain
operativo. El editor completo de senkosp (8 slots, fork, borrado) es bastante
más.

## Recetas

```text
git -C senkosp2dreamcast submodule update --init   # kit @ d42e228
python3 -I -c "..."    # diff track04.iso[:1189920] vs kofxi_payload.bin: 31 rangos
capstone 5.0.7 (CS_ARCH_SH, SH4|LITTLE_ENDIAN) sobre 0x8C021098..0x8C021348
```

`senkosp2dreamcast/` es un repositorio anidado sin versionar aquí
(`?? senkosp2dreamcast/`).
