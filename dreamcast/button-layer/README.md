# Capa externa de botones (GDI Dreamcast)

Remapea los botones del mando DC antes de la lógica Maple del port, sin tocar
TEST ni el BUTTON SETTINGS del save. Contexto y evidencia:
[`docs/research/runtime/dreamcast-button-config-senkosp-reuse-2026-11-22.md`](../../docs/research/runtime/dreamcast-button-config-senkosp-reuse-2026-11-22.md).

**Estado:** probado en hardware (GDEMU) para los layouts de ambos jugadores y los cheats; **los gatillos como Z y C están probados
solo en el host** (intérprete SH-4 mínimo, que además ejecuta el código real del juego cuando se da `KOFXI_TRACK04`).

## Qué hace

- Gancho de 6 bytes en `0x8C021190` (dentro de la función de `0x8C021170`): salta a un
  stub en `0x8C010114` (relleno de ceros sin referencias, `0x8C010113..0x8C0101FF`).
- 2 tablas de 32 bytes (jugador 1 y 2; los puertos C y D usan las mismas) en `0x8C0101B4`. Tabla en ceros = no cambia nada.
- **Gatillos:** el stub trata L como Z y R como C antes de la tabla, con las mismas reglas de histéresis que el juego, y los cuatro
  literales del juego que convertían L y R en E (`0x8C0211E0`, `0x8C021248`, `0x8C021250`, `0x8C0212D8`) pasan a `0xFFFFFFFF`. Si
  el layout no tiene Z, L sigue siendo E (como de fábrica).
- Con cheats, el stub encadena a una rutina en `0x8C03E560` (otro relleno de ceros) que escribe los registros en cada llamada.
- El stub conserva `r2`, escribe la palabra en `@r15` como el código original y vuelve a `0x8C021196`.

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
