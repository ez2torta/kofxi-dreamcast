# Capa externa de botones (GDI Dreamcast)

Remapea los botones del mando DC antes de la lógica Maple del port, sin tocar
TEST ni el BUTTON SETTINGS del save. Contexto y evidencia:
[`docs/research/runtime/dreamcast-button-config-senkosp-reuse-2026-11-22.md`](../../docs/research/runtime/dreamcast-button-config-senkosp-reuse-2026-11-22.md).

**Estado:** probado en hardware (GDEMU) para los layouts de ambos jugadores y los cheats; **los gatillos como Z y C están probados
solo en el host** (intérprete SH-4 mínimo, que además ejecuta el código real del juego cuando se da `KOFXI_TRACK04`).

`sh4layer.py` tiene lo común con NGBC (ensamblador y stub); la capa de NGBC está en [`../games/ngbc/layer.py`](../games/ngbc/layer.py).

**Pulso de moneda:** entre el stub y la rutina de moneda va un limitador (`build_coin_limit`): aunque el botón siga apretado, la moneda dura 8 lecturas
(~130 ms) y hay que soltar para meter otra. Sin él, el juego da `COIN ERROR` y se cuelga. Va en el cuerpo de una función de la placa que la conversión anula
(KOF XI `0x8C0FBE34`, NGBC `0x8C122D54`); el loader comprueba que siga anulada.

## Qué hace

- Gancho de 6 bytes en `0x8C021190` (dentro de la función de `0x8C021170`): salta a un
  stub en `0x8C010114` (relleno de ceros sin referencias, `0x8C010113..0x8C0101FF`).
- 2 tablas de 32 bytes (jugador 1 y 2; los puertos C y D usan las mismas) en `0x8C0101B4`. Tabla en ceros = no cambia nada.
- **Gatillos:** el stub trata L como Z y R como C antes de la tabla, con las mismas reglas de histéresis que el juego, y los cuatro
  literales del juego que convertían L y R en E (`0x8C0211E0`, `0x8C021248`, `0x8C021250`, `0x8C0212D8`) pasan a `0xFFFFFFFF`. Si
  el layout no tiene Z, L sigue siendo E (como de fábrica).
- Con cheats, el stub encadena a una rutina en `0x8C03E558` (otro relleno de ceros) que escribe los registros en cada llamada.
- El stub conserva `r2`, escribe la palabra en `@r15` como el código original y vuelve a `0x8C021196`.

## Moneda (función COIN)

En la placa Atomiswave la moneda **no** entra por el mando sino por el registro JAMMA `0xA0600280` (bits `0000dcba`, activos en bajo).
El port de megavolt anula esa lectura (`0x8C0F4BD2`: `mov.b @r1,r0` -> `mov #15,r0`), así que ningún botón puede insertar crédito:
solo sirve con free play. En el loader la moneda se pone en cualquier botón de un slot CUSTOM (de fábrica en ninguno); en `layer.py apply` se asigna con `--p1-coin Z`:

- redirige el literal `0xA0600280` del juego a un byte (`0x8C0101F4`) y restaura `mov.b @r1,r0`;
- el stub salta a una rutina en `0x8C03E638` que escribe ese byte: bit 0 = moneda del puerto A, bit 1 = puerto B (0 = pulsada);
- COIN sale por el bit 11 de la palabra (el «D» de Maple, como en el port de PC); la tabla fuerza ese bit a 1 salvo que se pulse el botón;
- solo cuenta en el puerto cuya tabla tiene COIN; los puertos C y D no tienen moneda. L actúa como Z: con `Z = COIN`, L inserta moneda;
- sin COIN en ninguna tabla no se toca nada del juego. Con créditos hay que compilar con `make dc-gdi FREEPLAY=0`.

**Estado: probado en el host** (intérprete SH-4 + el C del loader contra `layer.py`). El sitio del juego (`0x8C0F4BD2` y el literal que
carga r1) sale de la documentación y de `dc_conversion.json`; el loader lo comprueba antes de escribir y, si no coincide, no parchea
(`UNEXPECTED GAME BYTES`). `KOFXI_TRACK04=... python3 test_layer.py` lo verifica contra el juego real.

## Hotkeys y reset

- `HP+LP`, `HK+LK`, `LP+LK` y `HP+HK`: un botón que baja dos bits de salida a la vez; no necesitan código nuevo en el stub.
- La cadena del gancho termina siempre en la rutina de reset (`0x8C03E5EC`, 76 B): mira la palabra cruda del puerto A y, con START+A+B+X+Y
  pulsados 1 s (TMU0, que el juego deja a 781250 Hz), llama a la syscall `0x8C0000E0` con r4 = 1, igual que `arch_menu` de KOS.
  Su estado vive en `0x8C0101F8`.

## Uso

```sh
python3 -I dreamcast/button-layer/layer.py describe
python3 -I dreamcast/button-layer/layer.py apply \
  --src "King of Fighters XI GDI/track04.iso" \
  --out build/dc-button-layer/track04.iso --p1 alt --p2 stick
python3 -I dreamcast/button-layer/test_layer.py          # KOFXI_TRACK04=... añade comprobaciones del GDI
```

`apply` no sobrescribe el original, rechaza un GDI ya parcheado y no cambia el
tamaño de `track04.iso`. Para probar, copiar la carpeta del GDI y sustituir
`track04.iso`.

Layouts (`layer.py`, `LAYOUTS`): `port` (sin cambio), `alt` (A=LP B=HP X=LK Y=HK),
`stick` (Z=E además de C=E). `alt` y `stick` son propuestas, no decisiones.

## Supuestos y límites

- `FUNC_OUT` supone la asignación del readme del GDI (X=LP, A=LK, Y=HP, B=HK, E=bit 0).
  Si el save asigna otra cosa, las funciones del layout salen cambiadas.
  **Confirmar con el save real.**
- Los gatillos L y R siguen activando E (bit 0) por el port; esta capa no los toca.
- Una tabla por puerto: no distingue mando de stick ni soporta hot-swap.
- Sin menú todavía: el layout se elige al aplicar el parche. El loader futuro
  escribiría estas mismas tablas en RAM antes de saltar al juego.

## Layouts en JSON
`layouts.json` define los layouts (botón del mando -> función) y cuáles salen en el menú del loader, en orden. `layer.py` lo carga y valida (botones, funciones, máximo 6 botones, menú sin repetidos);
`gen_layer_header.py` y las pruebas leen `layer.MENU`. Para agregar un layout: añadir su entrada en `layouts.json`, ponerlo en `menu`, y correr `make dc-test`.
