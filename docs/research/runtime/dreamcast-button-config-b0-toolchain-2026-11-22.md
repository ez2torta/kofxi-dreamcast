# B0: toolchain SH-4 y KOS para el menú de botones (2026-11-22)

Plan: [plan-button-config-dreamcast](../../plans/plan-button-config-dreamcast.md). Host: Linux x86_64, sin `sudo` durante la compilación.

## Receta

1. `senkosp2dreamcast` @ `098b8ef`, kit @ `d42e228` (clonados en la raíz, ignorados por git).
2. KallistiOS @ `705c8629` en `tools/kos` (ignorado).
3. `tools/kos/utils/kos-chain`: `Makefile.cfg` copiado de `Makefile.dreamcast.cfg`, `toolchain_profile=stable`
   (GCC 15.2.0, binutils 2.45.1, newlib 4.6.0.20260123), `toolchain_path=$HOME/toolchains/dc/sh-elf`
   (`/opt` no era escribible), `make -j8`.
4. Falta de `makeinfo` rompió newlib (libgloss/doc, error 127). Solución: script `makeinfo` falso en el PATH
   (`~/toolchains/stubs/makeinfo`, crea la salida vacía). Solo afecta a documentación.
5. `tools/kos/environ.sh` desde `doc/environ.sh.sample` con `KOS_CC_BASE=$HOME/toolchains/dc/sh-elf`.
6. `make -j8` en `tools/kos`: `libkallisti.a` compila. Fallan solo `dcbumpgen` y `kmgenc` (falta `libjpeg-dev`), no necesarias.
   `utils/scramble` compila.

## Resultado

- `sh-elf-gcc --version` → 15.2.0; `kos-cc --version` → 15.2.0; KOS `705c8629`.
- `hello.c` con `kos-cc` → ELF SH-4 (text 194664, data 6612, bss 21816). **B0 cumplido.**
- Espacio: `tools/kos` 2,1 GB (incluye fuentes y tarballs de kos-chain, limpiables), toolchain 316 MB.

## Límites y hallazgos para B3

- Compilar `hello` no prueba que corra en emulador ni hardware.
- KOS enlaza en `0x8C010000` (`tooling.md`, `LOAD_OFFSET`), igual que la carga del juego. Hay que resolverlo.
- `kit/loader/rules.mk` está acoplado a senkosp (shims, `patch_table.h`, BIOS Naomi, `gd.c`). No sirve tal cual
  para KOF XI; hace falta un `main.c`/Makefile propios y reutilizar `menu.c`, `ctl_lib`, `handoff.S`.
