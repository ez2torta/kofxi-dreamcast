# Credits and provenance

**The first Dreamcast port of The King of Fighters XI is megavolt's work** (dreamcast-talk.com). This project
would not exist without it: the Atomiswave → Dreamcast conversion of the game program is his, and this repository
only rebuilds that port from your own ROMs and adds a loader on top.

| What | Author | License / status |
|---|---|---|
| Atomiswave → Dreamcast conversion of the game program: `dreamcast/gdi-from-rom/dc_conversion.json` (28 regions, 1272 B, unmodified) and `dc_conversion.S` (generated disassembly of those bytes) | **megavolt** | All rights remain with megavolt; **not** covered by this repo's MIT license. Included with credit; he was contacted and no reply has been received. If megavolt asks, it will be removed. |
| `dreamcast/gdi-from-rom/zone_notes.json` (annotations of the regions above) | Tortita | MIT; describes megavolt's work |
| Loader, menu, button layer, GDI assembly, templates generator | Tortita (ez2torta) | MIT, see [LICENSE](LICENSE) |
| `dreamcast/gdi-from-rom/nvram_unlocked.bin` (initial save, everything unlocked) | Tortita's own Flycast save | MIT |
| Button assignment in the initial save (`BUTTONS` in `nvram.py`, 10 bytes written in both copies) | **megavolt**, from his port's NVRAM (his readme's recommended mapping) | same terms as his conversion |
| Loader cover art: `dreamcast/loader/assets/cover_src.jpg`, embedded in `web/assets/1ST_READ.BIN` | Box art of the Dreamcast release, © SEGA / SNK Playmore | **not** covered by this repo's MIT license; included at the repository author's request, removed if the rights holders ask |
| `third_party/naomi-dc-port-kit/loader/handoff.S` | CaptainKoffski | MIT, see [notice](third_party/naomi-dc-port-kit/NOTICE.md) |
| `src/aw_crypto.py` | Python port of Flycast's `awcartridge.cpp`, originally MAME (Olivier Galibert, Andreas Naive) | BSD-3-Clause, see [LICENSES/BSD-3-Clause-MAME.txt](LICENSES/BSD-3-Clause-MAME.txt) |
| KallistiOS | KallistiOS project | BSD; downloaded separately. `web/assets/1ST_READ.BIN` links KOS, and `web/assets/IP.BIN` is the output of KOS `makeip` (homebrew bootstrap with the minimal unavoidable boot code) |
| Mad Gear, rematch and damage counter | ATG213 | **not included**; the loader keeps optional support |

## Code that depends on others' work
- `dreamcast/gdi-from-rom/gdrom_driver.S` is original code, but it is **not clean-room**: megavolt's conversion had been disassembled and read before writing it.
- `own_driver.py`, `gdrom_bench.py` and the patch layers use addresses of megavolt's converted program and of the original.
- `layer.py`, the loader and some tests contain a few original game bytes, used to check preconditions before patching.

No ROMs, disc images, BIOS or game IP.BIN are distributed; the only game artwork is the cover above. The King of Fighters XI is © SNK; Dreamcast and
Atomiswave are trademarks of their owners. Unofficial fan project, not affiliated with any of them.
