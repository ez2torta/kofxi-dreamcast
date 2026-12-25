# Builder web

Página estática que hace en el navegador lo mismo que `make dc-gdi` con plantillas generadas y el driver de megavolt:
identifica las ROM por tamaño y SHA-256 (sueltas o dentro de un `.zip`), las descifra en un worker, aplica la conversión,
arma el disco y lo entrega como carpeta (File System Access API, navegadores Chromium) o como `.zip` sin compresión.
También acepta una `fmem1` hackeada (por ejemplo Mad Gear): si no coincide el SHA-256 original se descifra y se valida la
cabecera de KOF XI; la conversión exige que cada zona tenga los bytes originales o los ya convertidos y conserva el resto
de los cambios del hack. En el desplegable opcional de layouts se puede elegir el layout inicial de P1/P2 y editar
CUSTOM 1/2; el builder parchea el bloque `web_cfg` de `1ST_READ.BIN` (los valores por defecto no cambian el binario).
Arma KOF XI o NGBC: reconoce el juego por las ROM y cambia solo (también hay dos botones). Las fichas están en `GAMES` (`core.js`).
Las ROM no salen del navegador. Publicada en https://ez2torta.github.io/kofxi-dreamcast/.

| Archivo | Qué es | Equivale a |
|---|---|---|
| `core.js` | descifrado, conversión, plantillas y disco final | `aw_crypto.py`, `roms.py`, `dc_conversion.py`, `gen_templates.py`, `assemble.py`, `make_gdi.py` |
| `zip.js` | leer el `.zip` del set y escribir el de salida | — |
| `worker.js`, `app.js`, `index.html`, `style.css` | página (inglés y español) | — |
| `assets/1ST_READ.BIN` | loader compilado con KOS `705c8629`, **con portada y sin Mad Gear** | `make dc-loader` |
| `assets/ngbc/` | loader e `IP.BIN` de NGBC (sin portada) | `make dc-loader GAME=ngbc` |
| `assets/IP.BIN` | `makeip` de KOS con los mismos campos que `gen_templates.py` | — |
| `nvram_unlocked.bin` (copiado de `dreamcast/gdi-from-rom/`) | save base; `core.js` aplica free play, idioma y botones como `nvram.py` |
| `test_core.mjs` | prueba en Node contra las ROM y un GDI de Python | — |

```sh
make web-test                                   # ROM de roms/: descifrado y track04
make web-test WEB_REF=build/gdi-kofxi           # además, los 5 archivos iguales al GDI de Python (mismo loader y opciones;
                                                #   LANG_GAME=es FREEPLAY=0 en ambos para probar otras)
make web-test GAME=ngbc WEB_REF=build/gdi-ngbc   # lo mismo con NGBC
make web-site && python3 -m http.server -d build/site 8000
make web-assets                                 # si cambia el loader: recompila y copia; vuelve a correr web-test
```

Al cambiar el pipeline de Python hay que cambiar `core.js` igual: la prueba exige los mismos bytes.
El workflow `.github/workflows/pages.yml` publica `build/site` en la rama `gh-pages` en cada push a `main` que toque la web.
