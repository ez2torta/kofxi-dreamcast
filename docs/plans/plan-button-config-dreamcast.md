# Plan: pantalla de button config al inicio del port Dreamcast

**Fecha:** 2026-11-22. **Estado:** B3 cumplido según el usuario (2026-11-22; sin hardware), B0 hecha (ver [informe](../research/runtime/dreamcast-button-config-b0-toolchain-2026-11-22.md)), B1 hecha en parte (capa externa v1), B2/B3 con loader mínimo compilado y GDI armado, sin probar (ver [informe](../research/runtime/dreamcast-button-config-loader-2026-11-22.md)).
**Rector:** plan maestro. Es parte del frente lateral
Dreamcast; no abre otro. Este plan detalla el trabajo y no mantiene hoja de ruta
propia. Evidencia y decisiones: [informe del 22-nov](../research/runtime/dreamcast-button-config-senkosp-reuse-2026-11-22.md).

## Objetivo

Que al arrancar el GDI de KOF XI aparezca un menú para elegir cómo se asignan los
botones del mando o stick DC, sin pasar por el menú TEST ni cambiar el save. La
asignación se aplica con la capa de remapeo que ya existe en
[`dreamcast/button-layer/`](../../dreamcast/button-layer/README.md).

## Estado de partida

- **Capa de remapeo (hecha, probada por el usuario en emulador, P1 solamente).** Gancho
  en `0x8C021190`, stub y 4 tablas por puerto en `0x8C03E560`. Con `--p1 alt` los
  botones A/B/X/Y salieron remapeados como se esperaba; L y R siguen siendo E (lo hace el
  port). Falta probar P2, stick y hardware.
- **Menú:** no existe. Requiere un loader compilado con KOS.
- **Toolchain:** no hay compilador de SH-4 en el host de investigación (ZimaOS, sin
  gcc ni make). Por eso este plan se continúa en una máquina Linux con toolchain.

## B0. Preparar la máquina Linux

1. Clonar este repo y la rama:
   ```sh
   git clone git@github.com:ez2torta/kofxi_aw_modding.git && cd kofxi_aw_modding
   git checkout dreamcast_port
   ```
2. Clonar senkosp2dreamcast como referencia (no se versiona aquí) y su kit:
   ```sh
   git clone git@github.com:CaptainKoffski/senkosp2dreamcast.git senkosp2dreamcast
   git -C senkosp2dreamcast checkout 098b8ef
   git -C senkosp2dreamcast submodule update --init      # kit @ d42e228
   ```
3. Instalar la toolchain según `senkosp2dreamcast/kit/docs/kb/tooling.md` §sh-elf / KOS:
   `sh-elf-gcc` 15.2.0 (dc-chain de KOS) y KallistiOS en el commit `705c8629`
   (`loader/rules.mk` rechaza otro). Comprobar con `sh-elf-gcc --version` y
   `git -C $KOS_BASE rev-parse --short HEAD`. Hacen falta además `python3`, `make` y
   `git`. `mkdcdisc`, `img4dc` y `scramble` solo si se quiere CDI; el GDI de KOF XI
   se genera de otra forma (B3).
4. Anotar versiones reales y el espacio usado en un informe fechado. El plan maestro
   limita builds grandes por espacio en disco: medir antes.

**Hecho (2026-11-22; toolchain en `~/toolchains/dc/sh-elf`).** Criterio: `sh-elf-gcc --version` da 15.2.0, KOS en `705c8629` y compila un
`hello` con `kos-cc`.

## B1. Capa de remapeo (en curso)

- Confirmar con el save el supuesto de `FUNC_OUT` (BUTTON SETTINGS: A/B/C/D/E ↔ SHOT 1 a 5).
- Probar P2 y stick con `--p2 stick`.
- Decidir si el layout `alt` y `stick` son los stock definitivos.

**Hecho cuando:** el usuario confirma P1, P2 y stick en emulador, y el supuesto de
`FUNC_OUT` queda resuelto con el save.

## B2. Definiciones del menú para KOF XI

Reutilizable del kit: `loader/menu.c` (371 líneas; solo incluye `kos.h`, `menu.h`,
`menu_layout.h`, `ctl_lib.h`), `loader/ctl_lib.c/.h` (con tests de host),
`scripts/gen_menu_assets.py` y `loader/handoff.S`.

1. `scripts/menu_def.py` propio: funciones LP, HP, LK, HK, E, NONE; botones de mando
   (A, B, X, Y; L y R fijos en E) y de stick (A, B, X, Y, Z, C); layouts stock `port`,
   `alt`, `stick`; textos y diseños. Partir del de senkosp (289 líneas).
2. Quitar o adaptar de `menu.c` la página de ajustes de juego (`menu_game_record`),
   que es de senkosp y no aplica a KOF XI.
3. Generar `menu_layout.h` y las hojas de sprites; revisar las vistas previas.
4. Pasar los tests de host de `ctl_lib` (compilador de host).

**Hecho cuando:** los assets se generan, el presupuesto de la hoja de sprites pasa, y
los tests de `ctl_lib` pasan en la máquina Linux.

## B3. Loader y disco

Decisión pendiente (hacer primero un spike): hoy `track03` solo trae `0GDTEX.PVR` y la
entrada de `1ST_READ.BIN`, que apunta al LBA 450000 donde está `track04.iso`
(el juego, 1,189,920 B). Opciones a evaluar:

- **A (preferida):** el loader pasa a ser el `1ST_READ.BIN` de `track03` (rehacer ese
  ISO9660 con el loader como archivo) y el juego sigue en `track04`, que el loader lee
  por sectores con `gd_sys`.
- **B:** el juego pasa a ser un archivo del ISO9660 y `track04` se reemplaza por el loader.

El loader: arranca KOS, muestra el menú, carga el juego en `0x8C010000` mediante
`handoff`, aplica el gancho en RAM, escribe las tablas en `0x8C03E5A0` con el layout
elegido por puerto, y salta a la entrada. El gancho en RAM evita parchear el disco.

**Avance 2026-11-22:** loader mínimo en `dreamcast/loader/`; el usuario reportó que el GDI con menú y el GDI sin menú funcionan. Falta hardware (B4).

**Hecho cuando:** el GDI arranca el juego sin menú (`LOADER_MENU` desactivado) sin
diferencias frente al GDI original.

## Layouts predefinidos

Cargados en el loader: JAPAN (defecto), CHILE y NEOGEO-CD, según el [informe de layouts](../research/runtime/dreamcast-button-layouts-2026-11-22.md). EXPERIMENTAL queda pospuesto: necesita remapeo de gatillos por jugador (segundo gancho), que no existe.

## Pendientes pedidos por el usuario

- Guardado de CUSTOM en la VMU y créditos: implementados, sin probar (ver [informe](../research/runtime/dreamcast-button-config-loader-2026-11-22.md) v6).
- Gatillos por jugador (incluye EXPERIMENTAL): largo plazo, requiere un segundo gancho.
- Mad Gear como base: GDI de prueba armado, con el rematch rápido actualizado de v10 a v11 (detalle); sin probar. Falta saber si hay una versión de Mad Gear más nueva.

- Cheats en el menú (TIME STOP, SAME CHARS, ALL BOSSES, LEADER CMD, super/tag infinitos): implementados y verificados en el host, sin probar en juego ([informe](../research/runtime/dreamcast-cheats-2026-11-22.md)).

## Mad Gear

Método para portar parches de EPR (Mad Gear y similares) al GDI: método.

## B4. Pruebas

1. Emulador (el usuario): menú visible, selección por puerto, el juego respeta el layout,
   arranque sin regresiones.
2. Hardware (el usuario): Dreamcast con GDEMU, mando y stick, hot-plug.

Un PASS dirigido no cierra el paquete; la evidencia es de un solo equipo.

## Riesgos

- **Colisión de direcciones:** KOS enlaza en `0x8C010000`, donde se carga el juego (B3).
- **Disco/mastering** es la parte más incierta (B3).
- **Hot-swap mando↔stick:** la capa actual usa una tabla por puerto y no distingue el
  dispositivo. Añadir una tabla por clase exige que el stub sepa la clase.
- **Supuesto de asignación del save**, hasta cerrarlo en B1.
- **Memoria libre** para el loader y el área de `0x8C03E560`: se verificó que es relleno sin
  referencias, pero no con la ejecución completa del juego.
- Todo lo anterior es análisis estático salvo lo marcado como probado por el usuario.


> **2026-11-23:** en consola (GDEMU) el guardado en la VMU **no funciona**; el resto del menú sí. Pendiente de diagnóstico y posible selector de VMU: ver el informe, sección 5.
