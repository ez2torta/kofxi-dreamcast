#!/usr/bin/env python3
"""Capa externa de botones para el GDI Dreamcast de KOF XI.

Remapea los botones del mando DC *antes* de que el juego los convierta (la
función 0x8C021170, parser Maple del port). No toca el menú TEST ni la
asignación de BUTTON SETTINGS del save: solo cambia qué bit llega a esa lógica.

Mecanismo (ver docs/research/runtime/dreamcast-button-config-senkosp-reuse-2026-11-22.md):
  - gancho de 6 bytes en 0x8C021190: `jmp @r1` a un stub (el literal 0x8C0211D8
    pasa de 0xFFFF0000 a la dirección del stub);
  - stub + tablas en 0x8C010114..0x8C0101FF (relleno de ceros entre el código de arranque y el siguiente bloque: ninguna
    referencia, salto ni literal apunta ahí; se comprobó con un barrido de todo el binario) y, con cheats, la rutina de
    cheats en 0x8C03E560 (otro relleno de ceros);
  - GATILLOS: L y R se tratan como Z (bit 8) y C (bit 0) *antes* de la tabla, con las mismas reglas y los mismos bytes de
    estado (histéresis) que usa el juego; los cuatro literales del juego que luego borran E por L/R se neutralizan
    (TRIG_LITERALS). Si el layout no tiene Z en la tabla, L actúa como E (comportamiento de fábrica);
  - tablas de 32 bytes: la 0 para el puerto A y la 1 para el B; los puertos C y D usan las de A y B (índice & 2).
    Tabla en ceros = pasa-todo.
  - ÍNDICE DEL PARSER: el juego recorre 24 huecos de dispositivo (4 puertos x 6 unidades) y llama al parser solo cuando
    el hueco es múltiplo de 6, así que `r6` vale 0, 6, 12 o 18 (puerto A, B, C, D), NO 0..3. Comprobado en el
    desensamblado del bucle (0x8C02145C..0x8C021576; 0x8C0FC374 devuelve el resto de i/6). Un stub que trate r6 como
    número de puerto lee fuera de las tablas para el jugador 2.

MONEDA (función COIN): en la placa Atomiswave la moneda NO viaja por el mando: el juego la lee del registro JAMMA 0xA0600280
  (bits 0000dcba, activos en bajo: a = moneda 1P, b = 2P). El port de megavolt sustituye esa lectura por una constante
  (0x8C0F4BD2: `mov.b @r1,r0` -> `mov #15,r0`), así que ningún botón del mando puede insertar crédito. Con COIN en alguna tabla:
    * el literal del juego que apunta a 0xA0600280 pasa a apuntar a COIN_WORD (un byte en el relleno de ceros) y se restaura
      `mov.b @r1,r0`: el juego lee ese byte como si fuera el registro;
    * el stub (variante coin) salta a una rutina en COIN_ADDR que mira el bit 11 (D) de la palabra ya remapeada y escribe el
      byte: bit 0 = moneda del puerto A, bit 1 = moneda del puerto B (0 = pulsada). Los puertos C y D no tienen moneda.
  COIN sale por el bit 11 de la palabra (el «D» de Maple, igual que el port de PC); la tabla lo fuerza a 1 para que un mando que
  informe D por error no inserte monedas. Se pulsa una vez por crédito, como un microswitch. Con créditos hay que compilar el
  disco con FREEPLAY=0 (con free play el juego ignora las monedas).

Tabla por puerto (u16 little-endian): [todas_las_fuentes, (fuente, salida) x 6, 0, 0, ...]
  "fuente" = máscara del botón DC, "salida" = máscara del bit que ve el juego.
Lógica (activa en bajo): res = raw | todas; por cada par con fuente pulsada
(raw & fuente == 0): res &= ~salida.

Uso:
  python3 -I layer.py apply --src "King of Fighters XI GDI/track04.iso" \
      --out build/dc-button-layer/track04.iso --p1 alt --p2 stick
  python3 -I layer.py describe
"""
import argparse
import importlib.util
import struct
import sys
from pathlib import Path

_sp = importlib.util.spec_from_file_location("sh4layer", Path(__file__).resolve().with_name("sh4layer.py"))
S = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(S)
globals().update({k: v for k, v in vars(S).items() if not k.startswith("_") and k != "build_stub"})   # ensamblador y constantes comunes

LOAD_BASE = 0x8C010000
PAYLOAD_LEN = 1189920

HOOK_ADDR = 0x8C021190      # mov.l pool,r1 / or r1,r0 / mov.l r0,@r15
HOOK_POOL = 0x8C0211D8      # 0xFFFF0000 -> dirección del stub
HOOK_RET = 0x8C021196       # mov.b @(3,r2),r0
HOOK_ORIG = struct.pack("<3H", 0xD111, 0x201B, 0x2F02)  # mov.l pool,r1 ; or r1,r0 ; mov.l r0,@r15
STUB_ADDR = 0x8C010114
STUB_END = 0x8C010200       # fin del relleno de ceros (exclusivo); empieza en 0x8C010113
TAB_OFF = 160               # las 2 tablas van a STUB_ADDR + TAB_OFF
# Gatillos analógicos del parser (0x8C021170): L = @(3, resp+8), R = @(2, resp+8). Umbrales y estados en BSS.
THR_ADDR = 0x8C135150       # +0 = umbral de pulsado (0xC0), +1 = umbral de soltado (0xA0); +2+hueco = estado de L; +0x1A+hueco = estado de R
STATE_R_OFF = 0x18          # el estado de R está 0x18 bytes después del de L
# Literales del juego que borran E por L (dos veces) y por R, y Z por R en la zona intermedia: se dejan en 0xFFFFFFFF.
TRIG_LITERALS = {0x8C0211E0: bytes.fromhex("feffffff"), 0x8C021248: bytes.fromhex("feffffff"),
                 0x8C021250: bytes.fromhex("feffffff"), 0x8C0212D8: bytes.fromhex("fffeffff")}
TRIG_NEUTRAL = bytes.fromhex("ffffffff")
TABLE_SIZE = 32
N_PORTS = 4
PORT_SLOT = 6               # r6 = puerto * PORT_SLOT (huecos de dispositivo: 4 puertos x 6 unidades)
N_PAIRS = 6

# --- cheats por frame (variante del stub; ver docs/research/runtime/dreamcast-cheats-2026-11-22.md) ---
# Con cheats activos el stub se encadena a una rutina que recorre registros (dirección u32, valor u16, tipo u16)
# y los escribe en la RAM del juego en cada llamada del gancho (varias por frame, idempotente).
CHEAT_ADDR = 0x8C03E558          # primer byte libre tras el último literal del driver de GD-ROM (0x8C03E554)
CHEAT_END = 0x8C03E676          # fin del relleno de ceros (exclusivo)
CHEAT_RECORDS_ADDR = CHEAT_ADDR + 40
# --- moneda (ver el docstring): rutina en la cola del relleno de ceros de los cheats; los registros de cheats terminan donde empieza ---
COIN_ADDR = 0x8C03E638          # rutina de moneda (60 B: 52 de código + 2 literales; acaba en 0x8C03E674)
LIMIT_ADDR = 0x8C0FBE34         # limitador del pulso de moneda (sh4layer.py), en una rutina de la placa que la conversión anula
LIMIT_STUB = bytes.fromhex("090009000b000900")     # nop; nop; rts; nop
COIN_BIT = 1 << 11              # salida de la función COIN en la palabra Maple (el \"D\" del Katana)
COIN_REG = 0xA0600280           # registro JAMMA de monedas de la placa (0000dcba, activo en bajo)
COIN_INSN = 0x8C0F4BD2          # lectura del registro: AW `mov.b @r1,r0` (1060); el port DC la cambia por `mov #15,r0` (0fe0)
COIN_INSN_AW = bytes.fromhex("1060")
COIN_INSN_DC = bytes.fromhex("0fe0")
COIN_SCAN = 0x40                # el `mov.l @(d,PC),r1` que carga el registro debe estar en los 64 B anteriores
COIN_WORD = STUB_ADDR + TAB_OFF + 2 * TABLE_SIZE    # byte que lee el juego en lugar del registro (0x8C0101F4, aún dentro del relleno del stub)
COIN_IDLE = 0x0F                # sin moneda: los 4 bits en alto
CHEAT_MAX_RECORDS = 13          # los que salen con todos los cheats activos
# --- reset (START+A+B+X+Y durante 1 s -> menú de la consola): SIEMPRE activo, es el último eslabón de la cadena del gancho ---
RESET_ADDR = CHEAT_RECORDS_ADDR + CHEAT_MAX_RECORDS * 8 + 4     # 0x8C03E5EC, tras el terminador de los registros de cheats
RESET_LEN = 76                  # acaba justo en COIN_ADDR
RESET_STATE = COIN_WORD + 4     # u32: TCNT0 cuando empezó la pulsación; 0 = no pulsado (0x8C0101F8, últimos bytes del relleno del stub)
RESET_MASK = 0x060E             # START, A, B, X, Y en la palabra cruda (activa en bajo)
RESET_TCNT = 0xFFD8000C         # TMU0: el juego lo deja contando hacia abajo a Pphi/64 = 781250 Hz (0x8C021DD0)
RESET_TICKS_HI = 12             # 12 << 16 ticks = 1,007 s
RESET_VEC = 0x8C0000E0          # syscall del BIOS; r4 = 1: menú de la consola (como arch_menu de KOS)
assert RESET_ADDR + RESET_LEN == COIN_ADDR
K16, K32 = 1, 0                 # el tipo va en el bit 0 de la dirección (todas están alineadas a 4): 1 = escritura de 16 bits
TEAM0, TEAM_STRIDE = 0x8C27CB54, 0x1F8
CHEATS = [  # (nombre, registros (dirección, valor, tipo)); direcciones medidas, ver el informe
    ("TIME STOP",    [(0x8C35AB38, 0x10, K32)]),         # flag de debug Time Stop: congela el reloj de ronda (probado en host)
    ("SAME CHARS",   [(0x8C35AB40, 0x80, K32)]),         # PS SAME (probado en host)
    ("ALL BOSSES",   [(0x8C35AB40, 0x7F, K32)]),         # PS GAI..MAGAKI (probado en host)
    ("LEADER CMD",   [(0x8C35AB3C, 0x20000000, K32)]),   # L CMD FREE (probado en host)
    # vida: 112 (máximo) en los 3 slots del equipo, no solo en el activo (así no hace falta leer cuál pelea)
    ("P1 INF LIFE",  [(TEAM0 + 0x150 + k * 0x20 + 4, 112, K16) for k in range(3)]),
    ("P2 INF LIFE",  [(TEAM0 + TEAM_STRIDE + 0x150 + k * 0x20 + 4, 112, K16) for k in range(3)]),
    ("P1 INF SUPER", [(TEAM0 + 0x88, 0xE0, K32)]),
    ("P2 INF SUPER", [(TEAM0 + TEAM_STRIDE + 0x88, 0xE0, K32)]),
    ("P1 INF TAG",   [(TEAM0 + 0x8C, 0xE0, K32)]),
    ("P2 INF TAG",   [(TEAM0 + TEAM_STRIDE + 0x8C, 0xE0, K32)]),
]


# Botones DC en la palabra Maple (activa en bajo).
SRC = {"C": 1 << 0, "B": 1 << 1, "A": 1 << 2, "Z": 1 << 8, "Y": 1 << 9, "X": 1 << 10}

# Bit de salida por función. Defecto = el port tal como lo documenta su readme
# (X=LP, A=LK, Y=HP, B=HK, E por C / gatillos). SUPUESTO: depende de la asignación
# BUTTON SETTINGS del save; confirmar con el save real.
FUNC_OUT = {"LP": 1 << 10, "HP": 1 << 9, "LK": 1 << 2, "HK": 1 << 1, "E": 1 << 0, "NONE": 0, "COIN": COIN_BIT,
            # hotkeys: un botón, dos golpes a la vez (la tabla admite varios bits de salida)
            "HP+LP": 1 << 9 | 1 << 10, "HK+LK": 1 << 1 | 1 << 2, "LP+LK": 1 << 10 | 1 << 2, "HP+HK": 1 << 9 | 1 << 1}

# Layouts por nombre: botón DC -> función, desde layouts.json (los botones no listados no cambian).

def load_layouts(path=None):
    """Lee layouts.json y valida botones, funciones y el menú. Devuelve (LAYOUTS, MENU)."""
    import json, pathlib
    d = json.loads((pathlib.Path(path) if path else pathlib.Path(__file__).with_name("layouts.json")).read_text(encoding="utf-8"))
    lays = {}
    for name, e in d["layouts"].items():
        m = e["map"]
        bad = [b for b in m if b not in SRC] + [f for f in m.values() if f not in FUNC_OUT]
        if bad or not m or len(m) > N_PAIRS:
            raise ValueError("layout %r inválido (%s)" % (name, bad or "vacío o con más de %d botones" % N_PAIRS))
        lays[name] = dict(m)
    menu = list(d["menu"])
    if not menu or len(set(menu)) != len(menu) or any(n not in lays for n in menu):
        raise ValueError("menu de layouts.json: vacío, repetido o con nombres inexistentes")
    return lays, menu


LAYOUTS, MENU = load_layouts()


def table_for(layout):
    """Bytes de una tabla de puerto para un layout (dict botón -> función) o None."""
    if layout is None:
        return bytes(TABLE_SIZE)
    pairs = []
    for btn, fn in layout.items():
        pairs.append((SRC[btn], FUNC_OUT[fn]))
    assert len(pairs) <= N_PAIRS
    allsrc = 0
    for s, o in pairs:
        allsrc |= s
        if o == COIN_BIT:
            allsrc |= COIN_BIT      # el bit D del crudo se fuerza a 1: solo la tabla puede ponerlo a 0 (moneda)
    words = [allsrc]
    for s, o in pairs:
        words += [s, o]
    words += [0] * (TABLE_SIZE // 2 - len(words))
    return struct.pack("<%dH" % len(words), *words)


def remap_raw(raw, table):
    """Modelo de referencia del stub: raw u16 activo en bajo -> u16."""
    allsrc, *rest = struct.unpack("<%dH" % (TABLE_SIZE // 2), table)
    res = raw | allsrc
    for i in range(N_PAIRS):
        s, o = rest[2 * i], rest[2 * i + 1]
        if raw & s == 0:           # incluye s == 0 (par vacío): salida 0, sin efecto
            res &= ~o & 0xFFFFFFFF
    return res & 0xFFFF


def table_has_coin(table):
    """True si algún par de la tabla (32 B) tiene como salida la moneda."""
    ws = struct.unpack("<%dH" % (TABLE_SIZE // 2), table)
    return any(ws[2 + 2 * i] == COIN_BIT for i in range(N_PAIRS))


def find_coin_pool(img, literal=COIN_REG):
    """Dirección del literal (pool) que carga el `mov.l @(d,PC),r1` más cercano por detrás de COIN_INSN, o None si no hay ninguno
    en COIN_SCAN bytes o su valor no es `literal`. img = bytes de la imagen (empieza en LOAD_BASE). Mismo criterio que el loader (C)."""
    for a in range(COIN_INSN - 2, COIN_INSN - COIN_SCAN - 2, -2):
        op = struct.unpack_from("<H", img, a - LOAD_BASE)[0]
        if op & 0xFF00 == 0xD100:
            pool = ((a + 4) & ~3) + (op & 0xFF) * 4
            if pool - LOAD_BASE + 4 > len(img):
                return None
            return pool if struct.unpack_from("<I", img, pool - LOAD_BASE)[0] == literal else None
    return None


def coin_site(img):
    """Comprueba que el juego es el del port (lectura de moneda anulada) y devuelve la dirección del literal; si no, SystemExit."""
    if bytes(img[COIN_INSN - LOAD_BASE:COIN_INSN - LOAD_BASE + 2]) != COIN_INSN_DC:
        raise SystemExit("moneda: 0x%08X no tiene la constante `mov #15,r0` del port (¿otro GDI o ya parcheado?)" % COIN_INSN)
    pool = find_coin_pool(img)
    if pool is None:
        raise SystemExit("moneda: no se encontró el literal 0x%08X que carga r1 antes de 0x%08X" % (COIN_REG, COIN_INSN))
    return pool


def build_stub(addr=STUB_ADDR, cheats=False, coin=False):
    """Stub común (sh4layer.py) con las direcciones de KOF XI. cheats=False: salta a la rutina de reset (RESET_ADDR); cheats=True: a
    CHEAT_ADDR; coin=True: a la rutina de moneda (COIN_ADDR), que encadena luego a lo anterior."""
    return S.build_stub(addr, TAB_OFF, THR_ADDR, LIMIT_ADDR if coin else CHEAT_ADDR if cheats else RESET_ADDR)


def cheat_records(mask):
    """Registros para la máscara de cheats (bit i = CHEATS[i]). Mismo (dirección, tipo): se combinan con OR."""
    out = []
    for i, (_, recs) in enumerate(CHEATS):
        if not mask >> i & 1:
            continue
        for a, v, k in recs:
            for j, (a2, v2, k2) in enumerate(out):
                if (a2, k2) == (a, k):
                    out[j] = (a, v2 | v, k)
                    break
            else:
                out.append((a, v, k))
    assert len(out) <= CHEAT_MAX_RECORDS
    return out


def build_cheat_routine(records, addr=CHEAT_ADDR):
    """Rutina (32 B de código + 8 B de literales) seguida de los registros (dirección|tipo, valor u32)."""
    bra_l = lambda at: w(0xA000 | (((2 - (at + 4)) // 2) & 0xFFF))
    code = [
        None,                          # +0   r3 = &registros (pool)
        w(0x6006 | 1 << 8 | 3 << 4),   # +2  L: mov.l @r3+,r1  (dirección | tipo)
        tst(1, 1),                     # +4   T = fin
        w(0x8900 | 8),                 # +6   bt done
        w(0x6006 | 4 << 8 | 3 << 4),   # +8   mov.l @r3+,r4  (valor)
        mov_imm(5, 1),                 # +10  r5 = 1
        tst(5, 1),                     # +12  T = (bit 0 == 0) -> 32 bits
        w(0x8900 | 2),                 # +14  bt w32
        w(0x7000 | 1 << 8 | 0xFF),     # +16  add #-1,r1
        bra_l(18),                     # +18  bra L
        w(0x2001 | 1 << 8 | 4 << 4),   # +20  (ranura) mov.w r4,@r1
        bra_l(22),                     # +22  w32: bra L
        w(0x2002 | 1 << 8 | 4 << 4),   # +24  (ranura) mov.l r4,@r1
        None,                          # +26  done: r1 = RESET_ADDR (pool)
        jmp(1),                        # +28
        NOP,                           # +30
    ]
    code[0] = mov_l_pc(3, (32 - 4) // 4)
    code[13] = mov_l_pc(1, (36 - (((addr + 26) & ~3) + 4 - addr)) // 4)
    blob = b"".join(code)
    assert len(blob) == 32 and addr % 4 == 0
    blob += struct.pack("<II", CHEAT_RECORDS_ADDR, RESET_ADDR)
    for a, v, k in records:
        blob += struct.pack("<II", a | k, v)
    return blob


def build_coin_routine(cheats=False, addr=COIN_ADDR):
    """Rutina de moneda (50 B de código + 2 literales), a la que salta el stub con la palabra final en r0, el hueco en @(8,r15) y
    r3 = &tabla + 2 + 4 * N_PAIRS (el stub acaba de leer la tabla del puerto entera).

    Solo cuenta si la tabla del puerto tiene COIN (bit 11 en su primera palabra) y el hueco es el 0 (puerto A) o el 6 (puerto B): fija
    el bit del byte COIN_WORD (A = bit 0, B = bit 1) a 0 si el bit 11 de la palabra está a 0 (la tabla puso COIN) y a 1 si no.
    Después encadena a la rutina de cheats (cheats=True) o a la de reset (RESET_ADDR). Registros: solo r1 y r3-r7 (de uso libre en el
    gancho); r0 y r2 no se tocan.
    """
    code = [mov_l_disp(1, 15, 2),   #  0 r1 = hueco (0, 6, 12, 18)
            add_imm(3, -(2 + 4 * N_PAIRS)),   #  2 r3 = &tabla del puerto
            mov_w(3, 7),   #  4 r7 = primera palabra (todas las fuentes)
            mov_imm(6, 8), shll8(6),          #  6 r6 = 0x0800 (bit D)
            tst(6, 7),              # 10 T = la tabla no tiene COIN
            bt(14),                 # 12 -> 44 (sin moneda en este puerto)
            None,                   # 14 r3 = &COIN_WORD (pool)
            mov_imm(5, 1),          # 16 r5 = máscara del puerto A
            tst(1, 1),              # 18 T = hueco == 0
            bt(3),                  # 20 -> 30
            mov_imm(5, 2),          # 22 r5 = máscara del puerto B
            mov_imm(7, 6),          # 24
            cmp_eq(7, 1),           # 26 T = hueco == 6
            bf(6),                  # 28 otro hueco -> 44
            mov_b(3, 4),            # 30 r4 = byte actual
            or_(5, 4),              # 32 r4 |= máscara (suelta)
            tst(6, 0),              # 34 T = bit D de la palabra a 0 (pulsada)
            bf(1),                  # 36 suelta -> 42
            not_(5, 5), and_(5, 4), # 38 pulsada: r4 &= ~máscara
            mov_b_st(4, 3),         # 42 *COIN_WORD = r4
            None,                   # 44 r1 = destino (pool)
            jmp(1), NOP,            # 46
            NOP]                    # 50 (los literales van alineados a 4)
    assert len(code) * 2 == 52
    code[7] = mov_l_pc(3, pc_disp(addr, 7, 52))
    code[22] = mov_l_pc(1, pc_disp(addr, 22, 56))
    return b"".join(code) + struct.pack("<II", COIN_WORD, CHEAT_ADDR if cheats else RESET_ADDR)


def build_reset_routine(addr=RESET_ADDR):
    """START+A+B+X+Y en el mando del puerto A durante 1 s -> menú de la consola. Último eslabón del gancho: vuelve a HOOK_RET.

    Mira la palabra CRUDA del mando (@r2), no la remapeada: la combinación no depende del layout. RESET_STATE guarda el TCNT0 del
    primer sondeo con todo pulsado y se pone a 0 al soltar cualquiera. Solo usa r1 y r3-r6 (r0 únicamente cuando ya no se vuelve).
    """
    ST, OUT, LIT = 50, 52, 60
    code = [mov_l_disp(5, 15, 2),       #  0 r5 = hueco
            tst(5, 5),                  #  2
            bf_(4, OUT),                #  4 no es el puerto A -> sale sin tocar el estado; si lo es, r5 = 0
            mov_w(2, 1),                #  6 r1 = botones crudos
            w(0x9000 | 3 << 8 | (58 - (8 + 4)) // 2),   #  8 r3 = RESET_MASK (mov.w pc)
            mov_l_pc(4, pc_disp(addr, 5, LIT)),         # 10 r4 = &RESET_STATE
            tst(3, 1),                  # 12 T = los cinco pulsados
            bf_(14, ST),                # 14 no -> estado = 0
            mov_l_pc(3, pc_disp(addr, 8, LIT + 4)),     # 16
            mov_l_ld(3, 5),             # 18 r5 = ahora
            mov_l_ld(4, 6),             # 20 r6 = inicio
            tst(6, 6),                  # 22
            bt_(24, ST),                # 24 recién pulsado -> estado = ahora
            sub(5, 6),                  # 26 r6 = ticks transcurridos (cuenta hacia abajo)
            shlr16(6),                  # 28
            mov_imm(5, RESET_TICKS_HI), # 30
            cmp_hs(5, 6),               # 32
            bf_(34, OUT),               # 34 aún no
            mov_l_pc(3, pc_disp(addr, 18, LIT + 8)),    # 36
            stc_sr(0), or_imm(0xF0), ldc_sr(0),         # 38 sin interrupciones
            mov_l_ld(3, 3),             # 44
            jmp(3), mov_imm(4, 1),      # 46 menú de la consola; no vuelve
            mov_l_st(5, 4),             # 50 ST
            mov_l_pc(1, pc_disp(addr, 26, LIT + 12)),   # 52 OUT
            jmp(1), NOP,                # 54
            w(RESET_MASK)]              # 58
    blob = b"".join(code) + struct.pack("<4I", RESET_STATE, RESET_TCNT, RESET_VEC, HOOK_RET)
    assert len(blob) == RESET_LEN and addr % 4 == 0
    return blob


def hook_patch(stub_addr=STUB_ADDR):
    """Bytes a escribir en HOOK_ADDR+2 (jmp @r1; nop) y en HOOK_POOL."""
    return {HOOK_ADDR + 2: jmp(1) + NOP, HOOK_POOL: struct.pack("<I", stub_addr)}


def build_patches(layouts_by_port, cheat_mask=0, coin_pool=None):
    """Parches {dirección: bytes}. Siempre 2 tablas (puertos A y B; C y D usan las mismas). cheat_mask != 0: variante con la
    rutina de cheats en CHEAT_ADDR. Los literales de gatillo del juego se neutralizan siempre (el stub ya trata L y R).
    Si alguna tabla tiene COIN hace falta coin_pool (dirección del literal 0xA0600280 del juego, ver find_coin_pool): se añaden la
    rutina de moneda, el byte COIN_WORD, el literal redirigido y la instrucción de lectura restaurada."""
    tabs = [table_for(layouts_by_port.get(p)) for p in range(2)]
    coin = any(table_has_coin(t) for t in tabs)
    if coin and coin_pool is None:
        raise ValueError("COIN pide la dirección del literal de moneda del juego (coin_pool)")
    stub, tab_addr = build_stub(cheats=bool(cheat_mask), coin=coin)
    tables = b"".join(tabs)
    assert TAB_OFF + len(tables) <= STUB_END - STUB_ADDR, "no cabe en el relleno de ceros"
    patches = dict(hook_patch())
    patches[STUB_ADDR] = stub + tables
    patches[RESET_ADDR] = build_reset_routine()
    if cheat_mask:
        blob = build_cheat_routine(cheat_records(cheat_mask))
        assert CHEAT_ADDR + len(blob) + 4 <= RESET_ADDR, "no cabe en el relleno de ceros"
        patches[CHEAT_ADDR] = blob
    if coin:
        routine = build_coin_routine(cheats=bool(cheat_mask))
        assert COIN_ADDR + len(routine) <= CHEAT_END and COIN_WORD + 4 <= STUB_END
        patches[COIN_ADDR] = routine
        patches[LIMIT_ADDR] = S.build_coin_limit(LIMIT_ADDR, COIN_ADDR)
        patches[COIN_WORD] = bytes([COIN_IDLE, 0, 0, 0])
        patches[coin_pool] = struct.pack("<I", COIN_WORD)       # el juego lee COIN_WORD en lugar de 0xA0600280
        patches[COIN_INSN] = COIN_INSN_AW                       # mov.b @r1,r0 (el port la había cambiado por mov #15,r0)
    for a in TRIG_LITERALS:
        patches[a] = TRIG_NEUTRAL
    return patches


ZERO_ZONES = ((STUB_ADDR, STUB_END), (CHEAT_ADDR, CHEAT_END))


def check_limit_zone(img):
    """El limitador va en el cuerpo de una función que la conversión anula (LIMIT_STUB justo antes): solo así es código muerto."""
    a = LIMIT_ADDR - LOAD_BASE
    if bytes(img[a - len(LIMIT_STUB):a]) != LIMIT_STUB:
        raise SystemExit("la función anulada antes de 0x%08X no está" % LIMIT_ADDR)


def unpatch(img):
    """Revierte la capa sobre una imagen (bytearray): gancho, literales, gatillos y las dos zonas de ceros. El limitador de moneda se queda:
    está en código muerto y sin el gancho nada salta a él."""
    o = lambda a: a - LOAD_BASE
    img[o(HOOK_ADDR):o(HOOK_ADDR) + 6] = HOOK_ORIG
    img[o(HOOK_POOL):o(HOOK_POOL) + 4] = bytes.fromhex("0000ffff")
    for a, orig in TRIG_LITERALS.items():
        img[o(a):o(a) + 4] = orig
    if bytes(img[o(COIN_INSN):o(COIN_INSN) + 2]) == COIN_INSN_AW:       # moneda: literal y lectura como las dejó el port
        pool = find_coin_pool(img, COIN_WORD)
        if pool is not None:
            img[o(pool):o(pool) + 4] = struct.pack("<I", COIN_REG)
        img[o(COIN_INSN):o(COIN_INSN) + 2] = COIN_INSN_DC
    for a, e in ZERO_ZONES:
        img[o(a):o(e)] = bytes(e - a)


def check_original(img):
    """El GDI debe ser el del port sin tocar: hook intacto, literales de gatillo originales y rellenos en ceros."""
    off = lambda a: a - LOAD_BASE
    got = img[off(HOOK_ADDR):off(HOOK_ADDR) + 6]
    if got != HOOK_ORIG:
        raise SystemExit("hook: bytes inesperados %s (¿GDI ya parcheado o distinto?)" % got.hex())
    if img[off(HOOK_POOL):off(HOOK_POOL) + 4] != bytes.fromhex("0000ffff"):
        raise SystemExit("literal 0x8C0211D8 inesperado")
    for a, orig in TRIG_LITERALS.items():
        if bytes(img[off(a):off(a) + 4]) != orig:
            raise SystemExit("literal de gatillo 0x%08X inesperado" % a)
    for a, e in ZERO_ZONES:
        if any(img[off(a):off(e)]):
            raise SystemExit("la zona 0x%08X no está en ceros" % a)


def apply(src, out, layouts_by_port):
    img = bytearray(open(src, "rb").read())
    if len(img) < PAYLOAD_LEN:
        raise SystemExit("track04 demasiado corto")
    check_original(img)
    coin = any(table_has_coin(table_for(layouts_by_port.get(p))) for p in range(2))
    if coin:
        check_limit_zone(img)
    for addr, data in build_patches(layouts_by_port, 0, coin_site(img) if coin else None).items():
        o = addr - LOAD_BASE
        img[o:o + len(data)] = data
    open(out, "wb").write(img)


def main(argv):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("apply")
    a.add_argument("--src", required=True)
    a.add_argument("--out", required=True)
    for p in ("p1", "p2"):
        a.add_argument("--" + p, choices=sorted(LAYOUTS) + ["none"], default="none")
    for p in ("p1", "p2"):
        a.add_argument("--" + p + "-coin", choices=sorted(SRC), help="botón del mando que inserta moneda (sustituye su función)")
    sub.add_parser("describe")
    args = ap.parse_args(argv)
    if args.cmd == "describe":
        for name, lay in LAYOUTS.items():
            print(name, lay)
        return 0
    if args.src == args.out:
        raise SystemExit("--out no puede ser --src: no se sobrescribe el original")
    lay = {i: (dict(LAYOUTS[v]) if v != "none" else None) for i, v in enumerate((args.p1, args.p2))}
    for i, btn in enumerate((args.p1_coin, args.p2_coin)):
        if btn:
            lay[i] = lay[i] or {}
            lay[i][btn] = "COIN"
            if len(lay[i]) > N_PAIRS:
                raise SystemExit("el layout de P%d ya usa %d botones: no cabe otro" % (i + 1, N_PAIRS))
    apply(args.src, args.out, lay)
    print("escrito", args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
