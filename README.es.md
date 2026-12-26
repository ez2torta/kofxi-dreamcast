# kofxi-dreamcast

*[Read in English](README.md)*

Arma un GDI de Dreamcast de **The King of Fighters XI** desde **tus propias ROM de Atomiswave**, con un loader que permite
elegir layouts de botones y cheats antes de empezar. No incluye ROM, imágenes de disco ni BIOS; el único arte del juego es la portada del loader (una por juego).

> **Créditos:** el primer port de KOF XI a Dreamcast es obra de **megavolt**. La conversión del programa de Atomiswave a
> Dreamcast que se usa aquí es suya, incluida sin cambios y con crédito. Este proyecto rearma ese port desde las ROM y le
> agrega un loader. Ver [NOTICE.md](NOTICE.md).

**También arma NeoGeo Battle Coliseum**, con el mismo loader: `GAME=ngbc` (o suelta su set en la web). Ver [NGBC](#neogeo-battle-coliseum).

## Builder web
**Sin instalar nada:** https://ez2torta.github.io/kofxi-dreamcast/ — suelta tus ROM (o el `.zip` del set) y descarga el GDI.
Todo corre en tu navegador; las ROM no se suben. Produce el mismo disco que `make dc-gdi` (ver [web/](web/README.md)).
También acepta una `fmem1` hackeada como la **Mad Gear** de Atomiswave: conserva sus cambios fuera de las zonas de
conversión a Dreamcast y el mismo loader y opciones funcionan sobre ella. Además permite elegir el layout inicial de P1/P2
y editar los slots CUSTOM 1/2 antes de armar el disco.

## Estado
- Loader con layouts y cheats: arranca en Flycast y en consola real; el menú completo y los cheats ya funcionan en hardware real.
- **Armado sin GDI de referencia** (`TEMPLATES=generated`, el predeterminado si no hay plantillas extraídas): los archivos del
  juego son idénticos byte a byte a los de referencia; un tester reportó que el disco armado en la web funciona.
- **Save inicial:** todos los personajes, subjefes y jefes desbloqueados, free play activo e inglés por defecto
  (`make dc-gdi LANG_GAME=es|ja FREEPLAY=0`), y el BUTTON SETTINGS del juego del port de megavolt (X=LP, A=LK, Y=HP, B=HK),
  que es lo que suponen los layouts del loader. El port no guarda ajustes, así que valen en cada arranque.
- Driver de GD-ROM propio (`DC_DRIVER=own`) y música alternativa: experimentales, sin probar en consola.

Se agradecen reportes en emulador y consola real (abre un issue).

## Requisitos
- Linux (o WSL), Python 3, `gcc`, `make`.
- [KallistiOS](https://github.com/KallistiOS/KallistiOS) en `tools/kos`, commit `705c8629`, con el toolchain `sh-elf` y
  `utils/makeip` compilado.
- Opcionales: Pillow (portada del loader), ffmpeg (música alternativa).
- En `roms/`: `ax3201p01.fmem1` y `ax3201m01.mrom1` … `ax3207m01.mrom7` del set de Atomiswave (se comprueba el SHA-256 de cada una;
  también se acepta una `ax3201p01.fmem1` hackeada como Mad Gear si conserva la cabecera de KOF XI y zonas de conversión válidas).

## Uso
```sh
make dc-roms     # descifra y verifica las ROM
make dc-gdi      # arma el disco en build/gdi-kofxi
make dc-test     # pruebas en el PC; omiten lo que falte
```

### NeoGeo Battle Coliseum
```sh
make dc-gdi GAME=ngbc               # build/gdi-ngbc, con free play
make dc-gdi GAME=ngbc FREEPLAY=0    # con monedas: el menú empieza en JAPAN+COIN (L = moneda)
```
- En `roms/` va `ngbc.zip` o sus archivos sueltos (`ax3301…`): se buscan por SHA-256, así que el nombre no importa.
- La conversión, la NVRAM y la capa vienen del proyecto **ngbc-dreamcast** ([créditos](dreamcast/games/ngbc/NOTICE.md)).
- Los layouts del menú son los de KOF XI más JAPAN+COIN. Sin cheats (la portada es
  `dreamcast/loader/assets/cover_ngbc.jpg`), y el idioma no se elige. Los layouts guardados con ngbc-dreamcast se leen.
- Dejar COIN apretado mete una sola moneda (un pulso de ~130 ms): el juego da COIN ERROR y se cuelga si la moneda queda puesta cerca de un segundo. Igual en KOF XI.
- Sin free play, un layout sin COIN no deja jugar: usa JAPAN+COIN o un CUSTOM con COIN.
- Probado en Flycast con el BIOS real; este builder aún no en consola.

### Con un GDI de referencia (opcional)
Si tienes el port de megavolt (el GDI cuyo `track04.iso` tiene SHA-256
`93c36dae070118d1f541d06778e0c70ac6e6589efe4bb78c3bd2224287b1c609`), puedes tomar de él las plantillas de arranque en vez de
generarlas; es la combinación probada hasta ahora:
```sh
make dc-templates REF="<carpeta del GDI>"   # una vez
make dc-gdi                                 # ahora usa TEMPLATES=reference
```

## Opcionales
- **Portada:** el loader muestra la carátula de Dreamcast (`dreamcast/loader/assets/cover_src.jpg`, © SEGA / SNK Playmore, ver [NOTICE.md](NOTICE.md)); cambia ese JPEG para usar otra. Necesita Pillow; sin Pillow el loader se compila sin portada.
- **Mad Gear:** el loader lo ofrece solo si existe `dreamcast/loader/madgear_data.h`, que no se incluye.
- **Driver de GD-ROM propio** (`DC_DRIVER=own`) y música alternativa: ver [gdi-from-rom](dreamcast/gdi-from-rom/README.md).

## Mapa
| Ruta | Qué es |
|---|---|
| [`dreamcast/loader/`](dreamcast/loader/README.md) | loader, menú, cheats y armado del disco final |
| [`dreamcast/button-layer/`](dreamcast/button-layer/README.md) | remapeo de botones |
| [`dreamcast/gdi-from-rom/`](dreamcast/gdi-from-rom/README.md) | ROM de Atomiswave a GDI base |
| `dreamcast/games/` | fichas de los juegos y lo propio de NGBC |
| `dreamcast/audio-mapeo/` | mapeo de la música de PS2 |
| [`web/`](web/README.md) | builder web estático (GitHub Pages) |
| `src/` | cifrado y sistema de archivos de las ROM |
| `docs/` | planes e informes fechados; son históricos y pueden citar archivos que no están aquí |

## Licencia
Código propio: [MIT](LICENSE). La conversión de megavolt, la de NGBC, la portada, `third_party/` y `src/aw_crypto.py` conservan sus propios términos;
ver [NOTICE.md](NOTICE.md). The King of Fighters XI y NeoGeo Battle Coliseum son © SNK. Proyecto no oficial.
