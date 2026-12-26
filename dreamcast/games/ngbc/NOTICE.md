# NeoGeo Battle Coliseum: procedencia

Estos archivos vienen de **ngbc-dreamcast**, una adaptación de este mismo proyecto hecha por sus colaboradores (MIT, [LICENSE](LICENSE)).

| Archivo | Qué es | Autor |
|---|---|---|
| `receita.json` (sin cambios) | cambios Atomiswave -> Dreamcast del programa: solo los bytes nuevos, ningún byte original de la ROM | La conversión es casi idéntica en el driver de GD-ROM a la del port de KOF XI de **megavolt**, por eso se le atribuye; **falta confirmar**. Derechos del autor, **no** cubierta por la MIT; se retira si la pide. La moneda, el reset y el logo de la VMU: colaboradores de ngbc-dreamcast (MIT) |
| `nvram.bin` (sin cambios) | ajustes iniciales, sin free play | colaboradores de ngbc-dreamcast |
| `layer.py`, `test_ngbc.py`, `test_apply.c`, `../../loader/vmu_logo_ngbc.h` | capa de botones, pruebas y logo, adaptados al loader común | colaboradores de ngbc-dreamcast y Tortita |

Cambios respecto del original: la NVRAM sale con la asignación de botones que hace calzar el juego con el menú (la original cambiaba puño fuerte y patada débil); el loader comprueba el juego con sumas en vez de llevar los bytes originales dentro (se compila sin la ROM y
en el binario publicado del juego solo van los 10 bytes de arranque que la capa restaura), el menú trae los layouts de KOF XI, el free play es opcional y las ROM se buscan por SHA-256.
Sin free play, el disco tiene el mismo programa y los mismos datos que el de ngbc-dreamcast; solo cambia el loader.

NeoGeo Battle Coliseum es © SNK.
