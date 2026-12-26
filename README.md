# kofxi-dreamcast

*[Leer en español](README.es.md)*

Builds a Dreamcast GDI of **The King of Fighters XI** from **your own Atomiswave ROMs**, with a loader that lets you
pick button layouts and cheats before the game starts. No ROMs, disc images or BIOS are included; the only game artwork is the loader's cover (one per game).

> **Credit where it's due:** the first Dreamcast port of KOF XI is **megavolt**'s work. The Atomiswave → Dreamcast
> conversion of the game program used here is his, included unmodified and credited. This project rebuilds that port
> from the ROMs and adds a loader on top. See [NOTICE.md](NOTICE.md).

**It also builds NeoGeo Battle Coliseum** with the same loader: `GAME=ngbc` (or drop its set in the web builder). See
[NGBC](#neogeo-battle-coliseum).

## Web builder
**No toolchain needed:** https://ez2torta.github.io/kofxi-dreamcast/ — drop your ROMs (or the set's `.zip`) and download
the GDI. Everything runs in your browser; the ROMs are never uploaded. It produces the same disc as `make dc-gdi`
(see [web/](web/README.md)). A patched/hacked `fmem1` such as the Atomiswave **Mad Gear** ROM is accepted too: its
changes outside the Dreamcast conversion zones are kept, and the same loader/options work over it. You can also pick
the initial P1/P2 layout and define the CUSTOM 1/2 slots before building the disc.

## Status
- Loader with button layouts and cheats: boots in Flycast and on a real console; the full menu and cheats now work on real hardware.
- **Building without a reference GDI** (`TEMPLATES=generated`, the default when there are no extracted templates): the game
  files are byte-identical to the reference; a tester reported the web-built disc working.
- **Initial save:** all characters, sub-bosses and bosses unlocked, free play on, English by default
  (`make dc-gdi LANG_GAME=es|ja FREEPLAY=0`), and the game's BUTTON SETTINGS of megavolt's port (X=LP, A=LK, Y=HP, B=HK),
  which the loader's layouts assume. The port doesn't save settings, so they apply on every boot.
- GD-ROM driver of our own (`DC_DRIVER=own`) and alternative music: experimental, untested on hardware.

Reports from emulators and real hardware are very welcome (open an issue).

## Requirements
- Linux (or WSL), Python 3, `gcc`, `make`.
- [KallistiOS](https://github.com/KallistiOS/KallistiOS) in `tools/kos`, commit `705c8629`, with the `sh-elf` toolchain and
  `utils/makeip` built.
- Optional: Pillow (loader cover art), ffmpeg (alternative music).
- In `roms/`: `ax3201p01.fmem1` and `ax3201m01.mrom1` … `ax3207m01.mrom7` from the Atomiswave set (each SHA-256 is checked;
  a hacked `ax3201p01.fmem1` such as Mad Gear is also accepted if it keeps the KOF XI header and valid conversion zones).

## Usage
```sh
make dc-roms     # decrypt and verify the ROMs
make dc-gdi      # build the disc in build/gdi-kofxi
make dc-test     # host tests; anything missing is skipped
```

Burn or copy `build/gdi-kofxi` to your ODE (GDEMU, etc.) or load it in an emulator.

### NeoGeo Battle Coliseum
```sh
make dc-gdi GAME=ngbc               # build/gdi-ngbc, free play
make dc-gdi GAME=ngbc FREEPLAY=0    # coins: the menu starts on JAPAN+COIN (L = coin)
```
- Put `ngbc.zip` or its loose files (`ax3301…`) in `roms/`: they are found by SHA-256, so names don't matter.
- The conversion, NVRAM and button layer come from the **ngbc-dreamcast** project ([credits](dreamcast/games/ngbc/NOTICE.md)).
- The menu has KOF XI's layouts plus JAPAN+COIN. No cheats (the cover is `dreamcast/loader/assets/cover_ngbc.jpg`), and the
  language can't be chosen. Layouts saved by ngbc-dreamcast are read.
- Holding COIN inserts a single coin (a ~130 ms pulse): the arcade game shows COIN ERROR and hangs if the coin stays in for about a second. Same in KOF XI.
- Without free play, a layout with no COIN button can't start a game: use JAPAN+COIN or a CUSTOM with COIN.
- Tested in Flycast with the real BIOS; this builder's disc is still untested on a console.

### With a reference GDI (optional)
If you have megavolt's port (the GDI whose `track04.iso` has SHA-256
`93c36dae070118d1f541d06778e0c70ac6e6589efe4bb78c3bd2224287b1c609`), you can take the boot templates from it instead of
generating them, which is the combination tested so far:
```sh
make dc-templates REF="<GDI folder>"   # once
make dc-gdi                            # now uses TEMPLATES=reference
```

## Optional extras
- **Cover art:** the loader shows the Dreamcast box art (`dreamcast/loader/assets/cover_src.jpg`, © SEGA / SNK Playmore, see [NOTICE.md](NOTICE.md)); replace that JPEG to use another one. Needs Pillow; without it the loader builds without a cover.
- **Mad Gear:** the loader offers it only if `dreamcast/loader/madgear_data.h` exists; it is not included.
- **Own GD-ROM driver** (`DC_DRIVER=own`) and alternative music: see [gdi-from-rom](dreamcast/gdi-from-rom/README.md).

## Layout
| Path | What it is |
|---|---|
| [`dreamcast/loader/`](dreamcast/loader/README.md) | loader, menu, cheats and final disc assembly |
| [`dreamcast/button-layer/`](dreamcast/button-layer/README.md) | button remapping |
| [`dreamcast/gdi-from-rom/`](dreamcast/gdi-from-rom/README.md) | Atomiswave ROMs → base GDI |
| `dreamcast/games/` | per-game settings and NGBC's own files |
| `dreamcast/audio-mapeo/` | PS2 music mapping |
| [`web/`](web/README.md) | static web builder (GitHub Pages) |
| `src/` | ROM decryption and filesystem |
| `docs/` | plans and dated reports (Spanish); they are historical and may mention files that are not here |

The internal docs and code comments are in Spanish.

## License
Code written for this project: [MIT](LICENSE). megavolt's conversion, NGBC's conversion, the cover art, `third_party/` and `src/aw_crypto.py` keep their own
terms; see [NOTICE.md](NOTICE.md). The King of Fighters XI and NeoGeo Battle Coliseum are © SNK. Unofficial fan project.
