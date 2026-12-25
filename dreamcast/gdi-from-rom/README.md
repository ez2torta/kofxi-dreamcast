# GDI de Dreamcast desde las ROM de Atomiswave

| Archivo | Qué hace |
|---|---|
| `roms.py` | descifra y verifica las ROM, con caché en `build/gdi-from-rom/cache`; acepta una `fmem1` hackeada (Mad Gear, etc.) comprobando su cabecera |
| `dc_conversion.py` | `extract`: genera la conversión desde un GDI de referencia; `apply`: produce `track04` (original verificado por SHA-256; hack válido si conserva cabecera y zonas) |
| `extract_templates.py` | extrae las plantillas del GDI de referencia |
| `gen_templates.py` | **experimental**: genera las plantillas sin GDI; arranque sin probar |
| `nvram.py`, `nvram_unlocked.bin` | NVRAM inicial (cola de `track03`): desbloqueado, free play e idioma; ver la cabecera de `nvram.py` |
| `assemble.py` | arma el GDI base (`--templates DIR`) |
| `build_all.py` | loader + base + disco final |
| `own_driver.py`, `gdrom_driver.S` | **experimental**: driver de GD-ROM propio (`DC_DRIVER=own`), sin probar en consola |
| `gdrom_bench.py`, `sh4sim.py` | banco de pruebas de los drivers en el PC |
| `music_pack.py`, `audio_swap.py`, `verify_music_gdi.py` | **experimental**: música alternativa |
| `zones_to_asm.py` | regenera `dc_conversion.S` (desensamblado de la conversión) |
| `r0_scan.py`, `fs_capacity.py` | análisis |

Con `--game ngbc`, `roms.py`, `nvram.py`, `gen_templates.py`, `assemble.py` y `build_all.py` arman NGBC; las fichas están en
[`../games/registry.py`](../games/registry.py). El driver propio, la música y las plantillas de referencia son solo de KOF XI.

Procedencia: [NOTICE.md](NOTICE.md). Uso: [README de la raíz](../../README.md).
