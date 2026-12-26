"""Capa de botones de NeoGeo Battle Coliseum (Dreamcast), aplicada en RAM por el loader. Adaptada de ngbc-dreamcast (MIT, ver LICENSE).

Base: el track04 de ngbc-dreamcast (receita.json), que ya trae el reset de 1 s, la moneda en L y el logo de la VMU. El disco la lleva intacta.
Camino de cada lectura del mando:
  0x8C022140 -> 0x8C010114 (reset de 1 s) -> STUB (gatillos + tabla, sh4layer.py) -> COIN -> 0x8C022146 (juego)
  * del reset solo cambia el literal de salida, en RESET_EXIT;
  * STUB, COIN y COIN_STATE van en rutinas de grabación de flash de la placa Atomiswave que la conversión ya anula
    (nop nop rts nop en 0x8C122B7E y 0x8C122C92); nada fuera de ellas apunta a esos trechos;
  * L y R pasan a Z y C antes de la tabla; los dos literales que hacían R = C en el juego se neutralizan;
  * el limitador (0x8C122D54) recorta la moneda a un pulso de ~130 ms: el juego da COIN ERROR y se cuelga si queda apretada más de ~1 s;
  * COIN sale por el bit 11, que se suelta antes de volver al juego; el estado va a COIN_STATE[hueco] (0 = P1, 6 = P2) y la rutina
    de monedas del juego (0x8C11BBC4) lee de ahí en vez de leer el gatillo L. La tabla fuerza siempre ese bit;
  * el logo de la VMU lo dibuja el loader; el trecho de arranque que lo dibujaba vuelve al original.

El loader comprueba lo que hay antes de escribir con una suma FNV por zona: así no hace falta la ROM para compilarlo ni se publican
bytes del juego dentro de él.
"""
import importlib.util
import struct
from pathlib import Path


def _load(name):
    sp = importlib.util.spec_from_file_location(name, Path(__file__).resolve().parents[2] / "button-layer" / (name + ".py"))
    m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    return m


S = _load("sh4layer")
globals().update({k: v for k, v in vars(S).items() if not k.startswith("_") and k != "build_stub"})     # ensamblador y constantes comunes
_K = _load("layer")
SRC, FUNC_OUT = _K.SRC, _K.FUNC_OUT
# Los layouts de layouts.json y, al final, el de ngbc-dreamcast: JAPAN con la moneda en L (Z), para jugar sin free play.
COIN_LAYOUT = "japan+coin"
LAYOUTS = dict(_K.LAYOUTS, **{COIN_LAYOUT: {"A": "LK", "B": "HK", "X": "LP", "Y": "HP", "C": "E", "Z": "COIN"}})
MENU = _K.MENU + [COIN_LAYOUT]

LOAD_BASE = 0x8C010000
PAYLOAD_LEN = 1395200
STUB_ADDR = 0x8C122B88
TAB_OFF = 160
TABLES_ADDR = STUB_ADDR + TAB_OFF
COIN_STATE = 0x8C122C68         # 24 bytes, uno por hueco
COIN_ADDR = 0x8C122C9C
LIMIT_ADDR = 0x8C122D54         # limitador del pulso de moneda (sh4layer.py), en otra rutina de grabación de flash anulada
DEAD = ((0x8C122B86, 0x8C122C90), (0x8C122C9A, 0x8C122CCC))
HOOK_RET = 0x8C022146
RESET_EXIT = 0x8C0101B4
THR_ADDR = 0x8C167244           # umbrales y estados de los gatillos (misma disposición que en KOF XI)


def table_for(layout):
    """Tabla de un jugador: [fuentes, (fuente, salida) x 6, 0...], en el orden de BTN (como layer_build_table). El bit 11 va siempre
    forzado a suelto, también con todo en STOCK: solo la tabla genera COIN."""
    ws = [COIN_BIT]
    for b in BTN:
        if b in layout:
            ws[0] |= SRC[b]
            ws += [SRC[b], FUNC_OUT[layout[b]]]
    return struct.pack("<16H", *(ws + [0] * (16 - len(ws))))


def build_stub():
    return S.build_stub(STUB_ADDR, TAB_OFF, THR_ADDR, LIMIT_ADDR)


def build_coin(addr=COIN_ADDR):
    """r0 = palabra final, @(8,r15) = hueco. Deja COIN_STATE[hueco] = 1 si está pulsada, suelta el bit 11 y vuelve al juego."""
    code = [mov_l_disp(1, 15, 2), mov_imm(6, 8), mov_l_pc(3, pc_disp(addr, 2, 24)), shll8(6), add(1, 3), tst(6, 0), movt(4),
            mov_b_st(4, 3), or_(6, 0), mov_l_pc(1, pc_disp(addr, 9, 28)), jmp(1), mov_l_st(0, 15)]
    return b"".join(code) + struct.pack("<II", COIN_STATE, HOOK_RET)


def edits():
    """[(dirección, bytes nuevos, FNV-1a de los bytes que debe haber)] sobre el track04 de la receta; las tablas van después, en TABLES_ADDR."""
    h = bytes.fromhex
    return [
        (0x8C010012, h("0fa00900090009000900"), 0x37A6E2A7),             # arranque: vuelve a `bra 0x8C010034` (sin el logo del juego)
        (RESET_EXIT, struct.pack("<I", STUB_ADDR), 0x4474AE76),
        (0x8C0101E4, bytes(20), 0xD03DB099),                              # estados del reset (antes, código del logo)
        (0x8C022200, h("ffffffff"), 0x8E5B0AA0), (0x8C022288, h("ffffffff"), 0x8E5B0AA0),   # R ya no borra el bit de C
        (0x8C11BBCA, h("0fa000e1"), 0x29FDFC60),                          # moneda: bra 0x8C11BBEC ; mov #0,r1
        (0x8C11BC28, struct.pack("<I", COIN_STATE), 0x144E55AB),
        (STUB_ADDR, build_stub()[0] + bytes(2 * TABLE_SIZE), 0x6050FCAF),
        (COIN_STATE, bytes(24), 0x242A2B12),
        (COIN_ADDR, build_coin(), 0xA12543A8),
        (LIMIT_ADDR, S.build_coin_limit(LIMIT_ADDR, COIN_ADDR), 0x27F091D3),
        (0x8C158000, bytes(0x2C0), 0xA2F471D3),                           # zona del logo: ceros, como en la ROM
    ]


assert TABLES_ADDR + 2 * TABLE_SIZE <= COIN_STATE and COIN_STATE + 24 <= DEAD[0][1]
assert DEAD[1][0] <= COIN_ADDR and COIN_ADDR + len(build_coin()) <= DEAD[1][1]
