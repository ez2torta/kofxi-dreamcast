# Dreamcast: música PS2 / PS2 arrange en 31 pistas (zona virtual del filesystem)

Estado: **implementado y verificado en el PC; sin probar en Flycast ni en consola.** Solo con `--driver own`. Sustituye al toggle de una sola pista (`--toggle-adx`) del [informe del 23-nov](dreamcast-audio-ps2-adx-intro-2026-11-23.md), que dejó de existir.

## 1. Mapeo
`dreamcast/audio-mapeo/mapa-musica.csv`: 37 pistas arcade → entrada PS2 (`e…`, impar) y arrange (par), rellenado a mano. Se comprobó con la huella tonal (croma, ventana de 30 s con desfase libre) contra las 86 pistas PS2: en las 37 la PS2 normal es la mejor coincidencia (0,974–1,000); en los 9 endings, además, el arrange es la segunda (0,90–0,96). En 6 filas cortas (Agent Team, Hayate, Winner, Opening, After Magaki, Continue Service) el arrange no quedó segundo, pero la medida es menos fiable con pistas cortas.

## 2. Por qué no cabe «en su sitio»
- El record de un archivo G1ROM guarda un solo tamaño y la mask ROM tiene 220 MB usados y menos de 3 MB libres; las 37 pistas pasarían de 71,5 MB a ~180 MB (cada pista mide el mayor de las tres versiones).
- **Zona virtual:** el juego deduce el banco del desplazamiento plano F (`banco = F // 0x6000000`) y la dirección AW es `F + banco · 0x02000000`; el driver propio lee los records siempre del banco 0 (`wrap`). Basta con apuntar los records a desplazamientos después de la mask ROM 7 (F ≥ `0xE004000`, tras la cola de 8 sectores del track03). Probado en el runtime con el juego real y records modificados (`KOFXI_DECRYPTED_DIR`, `KOFXI_CART_TRACE`): F `0xE100000` → `bank=2`, `dma=0x14100000`; F `0x12100000` → `bank=3`, `r6 = 0x18100000 − 0x11000` (el modelo de cartucho del runtime no tiene tabla en el banco 3, el Dreamcast sí no la necesita).
- Capacidad: banco 2 desde F `0xE004000` hasta `0x12000000` (64 MB) y banco 3 desde `0x12011000` hasta `0x18000000` (96 MB; los primeros `0x11000` de un banco no se usan, porque con `flag = 3` el driver ve `r6 = AW − 0x11000` y el cambio de hueco se evaluaría mal). Un archivo no cruza el cambio de banco.

## 3. Disco
- **track03** = cabecera + mroms + cola + **tres ventanas iguales en disposición** (arcade en el sitio que el juego espera, PS2, arrange), cada una de `W` bytes. Con las 31 pistas: `W` = 158,4 MB, track03 = 733,8 MB (termina en LBA ~403.000; el track04 empieza en 450000).
- **Driver** (`gdrom_driver.S`): tras calcular el sector con la ruta normal (flag y huecos ya aplicados), si `sel ≠ 0` y `lo ≤ FAD < hi`, suma `delta[sel]`. Se agregó el tercer hueco de banco (`r6 ≥ 0x18000000`). Bloque `{'INTR', sel, lo, hi, delta1, delta2}` en `0x8C03F1B0`; lo escribe el builder (`lo/hi` en sectores, `delta1 = W/2048`, `delta2 = 2W/2048`) y el loader solo escribe `sel` (botón B, ahora «MUSIC»).
- Esto corrige el defecto de la primera versión (23-nov): el juego llama al driver con `flag = 3` y `r6 = AW − 0x11000`; comparar `r6` con direcciones absolutas redirigía mal las lecturas (síntoma: arcade 2–3 s y luego el último medio segundo en bucle). Ahora la comparación es sobre el FAD final y el flag no interviene.

## 4. ADX
`audio_swap.adx_ps2_to_arcade`: v4 → v3 conservando el tamaño de cabecera y los puntos de loop. El bloque de 24 bytes de loop pasa de `0x20..0x37` (v4) a `0x14..0x2B` (v3); el inicio del loop queda alineado a sector igual que en los ADX arcade (la cabecera se rellenó con ese fin). Se descarta el historial del decodificador de v4 (±6 muestras) y el relleno del AFS tras el cierre del flujo. Se convirtieron las 74 pistas; el audio decodificado por ffmpeg es **idéntico** al original PS2 (4 pistas comparadas, con y sin loop).

## 5. Receta
```sh
source tools/kos/environ.sh
python3 -I dreamcast/gdi-from-rom/music_pack.py build --roms roms --afs build/musica-mapeo/work/KOFXIBGM.AFS --map dreamcast/audio-mapeo/mapa-musica.csv --out build/music-pack
python3 -I dreamcast/gdi-from-rom/build_all.py --roms roms --out build/gdi-kofxi-music --driver own --music-pack build/music-pack
python3 -I dreamcast/gdi-from-rom/verify_music_gdi.py --gdi build/gdi-kofxi-music --pack build/music-pack
```
Prioridad (en `music_pack.py`): opening, selección de personaje y de orden, los 16 temas de combate, luego el resto en el orden del CSV. **Entraron 31 de 37; quedan sin alternativa** (como en el arcade): Endings 6 a 9, Staff Roll y Continue Service (no caben en los 160 MB).

## 6. Verificación hecha
- `make dc-test`: 25 pruebas del driver (tercer hueco, redirección sobre FAD, ambos flags, mutaciones detectadas: sin el hueco 4 pruebas fallan, sin el delta 2), 10 de `test_music_pack.py` (conversión con y sin loop, rechazo de loop incoherente o sin cierre, colocación y reglas de banco, parcheo de records).
- `verify_music_gdi.py` sobre el GDI generado: lee el record del track03 como el juego, calcula el `r6`, corre el driver en el banco SH-4 y comprueba el contenido del sector pedido: 31 pistas × 3 selecciones × 4 posiciones + archivos ajenos = 378 lecturas OK.

## 7. Qué no se sabe
- Que el juego en Dreamcast acepte archivos de más de 4 MB o records fuera de su ROM (el runtime lo acepta; el camino Dreamcast solo se probó en el banco).
- Calidad y velocidad de las 31 pistas de oído; que el relleno de ceros tras el cierre del ADX no moleste; que 48 kHz estéreo aguante la CPU en combate.
- Loops: se copian los de la cabecera PS2; si el motor arcade los trata distinto del PS2 se oirá en el punto de repetición.
- Todo en consola (GDEMU, track03 de 734 MB).

## 8. Primera prueba en consola (anotado el 27-nov)
Según el usuario, relatando la prueba de un tercero en una Dreamcast real: salió mal y hubo hipos en partes de la pelea. No se registraron el GDI exacto, el medio ni la opción del menú, y el build no se había probado antes en Flycast. Las secciones anteriores describen solo lo verificado en el PC. Sigue en el [plan de música](../../plans/plan-musica-dreamcast.md).
