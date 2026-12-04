# Gatillos L y R como Z y C en la capa de botones (2026-11-23)

Parte del plan de Mad Gear y gatillos (lote T). **Probado en el host; sin probar en consola.**

## Qué cambia para el usuario

- En el mando, **L actúa como Z y R como C** antes de aplicar el layout. Un layout pensado para stick (por ejemplo MEXICO, que usa Z y C)
  funciona entonces en el mando.
- JAPAN, CHILE y NEOGEO-CD no cambian: tienen Z = E y C = E, y de fábrica L y R eran E.
- Un CUSTOM sin Z en su tabla (Z en STOCK) conserva el comportamiento de fábrica: L sigue siendo E. R es C, y C sin cambio es E.
- Un CUSTOM que asigna Z o C a otra función ahora también mueve L y R a esa función.

## Cómo lo hace el juego (desensamblado de `0x8C021170`, lo que el stub reproduce)

| Qué | Dónde | Regla |
|---|---|---|
| L analógico | byte `@(3, resp+8)` | pulsado si `>= [0x8C135150]` (0xC0 en la prueba; es BSS, lo fija el juego); suelto si `<= [0x8C135151]` (0xA0) |
| R analógico | byte `@(2, resp+8)` | igual |
| Estado de L | `0x8C135152 + hueco` | 1 si estaba pulsado; en la zona intermedia manda este estado |
| Estado de R | `0x8C13516A + hueco` | igual |
| Efecto | literales `0x8C0211E0`, `0x8C021248` (L), `0x8C021250` (R pulsado) | `0xFFFFFFFE`: borra el bit 0 (E) de la palabra |
| Rareza de R | literal `0x8C0212D8` | R en la zona con estado borra el bit 8 (Z), no E |

El código del juego corre **después** del gancho, así que sus efectos no pasan por la tabla. Las comparaciones usan `mov.b` con extensión de signo y
`cmp/hs` / `cmp/hi`: el stub usa exactamente las mismas instrucciones, para que los casos límite coincidan.

## Diseño

1. El stub lee `L`, `R`, los umbrales y los bytes de estado, y calcula `pulsado = (v >= alto) | ((v > bajo) & estado)`.
2. L borra el bit de Z (bit 8) del crudo, o el de E (bit 0) si la tabla del jugador no tiene Z como fuente; R borra el bit de C (bit 0).
3. Sigue el remapeo por tabla de siempre.
4. Los cuatro literales del juego pasan a `0xFFFFFFFF` (el loader comprueba antes los bytes originales y no escribe nada si alguno difiere).
   Las escrituras del juego a los bytes de estado se mantienen: la histéresis sigue funcionando.

**Cambio de comportamiento a propósito:** con R en la zona intermedia y estado 1, el juego borraba Z (algo sin efecto con JAPAN, CHILE y NEOGEO-CD
tras la tabla, salvo que Z=E lo convertía en E). Ahora esa situación es C pulsado, consistente con L.

## Espacio

El relleno de ceros de `0x8C03E560` quedaba lleno en la variante con cheats (2 B libres). El stub nuevo (160 B con literales) más las 2 tablas (64 B) van a
`0x8C010114..0x8C0101FF` (224 de 236 B). Antes de usarlo se barrió el binario completo:

- zona de ceros real: `0x8C010113..0x8C010200` (237 B); lo que la rodea es código de arranque (termina en `rts` en `0x8C010110`) y relleno de `nop` desde `0x8C010200`;
- ningún literal de 32 bits (a cualquier alineación) apunta dentro; ningún `bra/bsr/bt/bf`, `mova` ni carga PC-relativa la alcanza. La única coincidencia
  (`0x8C01022C`) es un literal de datos (`0x000089AF`) leído como instrucción.

La rutina de cheats pasa sola a `0x8C03E560`; su capacidad sube de 13 a 29 registros (el máximo real es 13 con todos los cheats). Siempre hay dos tablas
(los puertos C y D ya usaban las de A y B).

## Resultados (host)

- `test_layer.py` (23 pruebas; con `KOFXI_TRACK04` apuntando al original):
  - el stub contra un modelo en Python para 7 layouts x 4 puertos x 10 valores de L x 10 de R x 4 combinaciones de estado x 11 entradas, con y sin cheats;
  - casos de histéresis explícitos (zona intermedia con y sin estado, estado de un jugador no afecta al otro);
  - **ejecución del código real del juego** de `0x8C021190` a `0x8C021272` en la imagen original y en la parcheada, para JAPAN, CHILE y NEOGEO-CD: la palabra que deja el stub
    es exactamente la tabla aplicada a lo que deja el juego de fábrica (incluida la rareza de R), y los bytes de estado quedan igual;
  - L = E sin Z en la tabla; neutralización de los literales; ida y vuelta de `unpatch`.
- `test_builder.py`: el C (`apply_layer`) da la misma imagen que `layer.py` para 3072 combinaciones de máscara de cheats y layouts y **rechaza sin escribir** ante un literal de
  gatillo distinto o una zona de ceros no vacía; Mad Gear no pisa ninguna zona de la capa.
- `make_gdi.py --unpatch-layer` y `gen_madgear_data.py` revierten también las imágenes con la capa antigua (stub en `0x8C03E560`).

## No demostrado

- **Nada de esto se probó en consola ni en emulador.** Dos GDI de prueba: `build/gdi-triggers` (menú normal) y `build/gdi-diag-trig` (etapa 4: compara por bloques la RAM
  del juego con la esperada; defaults JAPAN / CHILE, sin cheats, Mad Gear apagado).
- Cómo reportan L y R el mando y el GDEMU no está medido; un stick debería dar 0.
- Que nadie escriba en `0x8C010114..0x8C0101FF` durante la ejecución es una inferencia estática (no hay referencias), no una medición.
- `LOADER_TRIGGERS` (interruptor de compilación previsto en el plan) **no se implementó**: con el stub nuevo no existe un modo «gatillos de fábrica» coherente. La retirada es
  volver al commit anterior.

## Reproducir

```sh
python3 -I dreamcast/button-layer/test_layer.py                    # KOFXI_TRACK04=<track04 original> añade la ejecución del código real
gcc -o /tmp/ta dreamcast/loader/test_apply.c && python3 -I dreamcast/loader/test_builder.py /tmp/ta
```
