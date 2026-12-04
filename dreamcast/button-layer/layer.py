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
import struct
import sys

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
CHEAT_ADDR = 0x8C03E560
CHEAT_END = 0x8C03E676          # fin del relleno de ceros (exclusivo)
CHEAT_RECORDS_ADDR = CHEAT_ADDR + 40
CHEAT_MAX_RECORDS = (CHEAT_END - CHEAT_RECORDS_ADDR - 4) // 8   # 29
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
FUNC_OUT = {"LP": 1 << 10, "HP": 1 << 9, "LK": 1 << 2, "HK": 1 << 1, "E": 1 << 0, "NONE": 0}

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
    for s, _ in pairs:
        allsrc |= s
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


# ---- ensamblador mínimo SH-4 (little-endian) -------------------------------
def w(x):
    return struct.pack("<H", x)

def mov_l_pc(n, disp):  return w(0xD000 | n << 8 | disp)          # mov.l @(disp*4,PC),Rn
def mov_l_disp(n, m, d4): return w(0x5000 | n << 8 | m << 4 | d4)   # mov.l @(d4*4,Rm),Rn
def shll2(n):   return w(0x4008 | n << 8)
def shll(n):    return w(0x4000 | n << 8)
def add(m, n):  return w(0x300C | n << 8 | m << 4)
def mov(m, n):  return w(0x6003 | n << 8 | m << 4)
def mov_imm(n, i): return w(0xE000 | n << 8 | (i & 0xFF))
def movw_inc(m, n): return w(0x6005 | n << 8 | m << 4)            # mov.w @Rm+,Rn
def or_(m, n):  return w(0x200B | n << 8 | m << 4)
def and_(m, n): return w(0x2009 | n << 8 | m << 4)
def not_(m, n): return w(0x6007 | n << 8 | m << 4)
def tst(m, n):  return w(0x2008 | n << 8 | m << 4)
def bf(disp):   return w(0x8B00 | (disp & 0xFF))
def dt(n):      return w(0x4010 | n << 8)
def mov_l_st(m, n): return w(0x2002 | n << 8 | m << 4)            # mov.l Rm,@Rn
def jmp(n):     return w(0x402B | n << 8)
def movt(n):    return w(0x0029 | n << 8)
def shll8(n):   return w(0x4018 | n << 8)
def shlr8(n):   return w(0x4019 | n << 8)
def cmp_hs(m, n): return w(0x3002 | n << 8 | m << 4)              # T = Rn >= Rm (sin signo)
def cmp_hi(m, n): return w(0x3006 | n << 8 | m << 4)              # T = Rn > Rm (sin signo)
def mov_b(m, n): return w(0x6000 | n << 8 | m << 4)               # mov.b @Rm,Rn (con extensión de signo)
def mov_w(m, n): return w(0x6001 | n << 8 | m << 4)               # mov.w @Rm,Rn
def mov_b_r0(m, d): return w(0x8400 | m << 4 | d)                 # mov.b @(d,Rm),R0
def add_imm(n, i): return w(0x7000 | n << 8 | (i & 0xFF))
def xor_(m, n): return w(0x200A | n << 8 | m << 4)
def tst_imm(i): return w(0xC800 | (i & 0xFF))                     # tst #i,R0
NOP = w(0x0009)


def build_stub(addr=STUB_ADDR, cheats=False):
    """Devuelve (bytes del stub+literales, dirección de las tablas).

    Orden: (1) elige la tabla del jugador (hueco & 2); (2) gatillos: L -> Z y R -> C, con la histéresis del juego;
    (3) remapeo por tabla; (4) deja la palabra en @r15 y sigue. cheats=False: vuelve al juego (HOOK_RET);
    cheats=True: salta a CHEAT_ADDR. El código es el mismo en las dos variantes, solo cambia el último literal.
    Registros: r2 (puntero a la respuesta) no se toca; r1, r3-r7 y r0 son de uso libre en el gancho.
    """
    code = [mov_l_disp(1, 15, 2),   #  0 r1 = hueco de dispositivo (@(8,r15)): 0, 6, 12, 18
            None,                   #  1 r3 = &tablas (pool)
            mov_imm(4, 2), and_(1, 4),                # r4 = hueco & 2 (0 en A y C, 2 en B y D)
            shll2(4), shll2(4), add(4, 3),            # r3 += r4 * 16 -> tabla 0 o 1
            mov(0, 4),                                # r4 = botones crudos (activos en bajo)
            None,                   #  r6 = &umbrales (pool)
            add(6, 1),                                # r1 = umbrales + hueco (para el byte de estado)
            mov_w(3, 0), shlr8(0), tst_imm(1), movt(5)]   # r5 = 1 si la tabla NO tiene Z (L actuará como E)
    for trig in ("L", "R"):
        if trig == "R":
            code += [None]                            # r6 = &umbrales (pool)
        code += [mov_b_r0(2, 3 if trig == "L" else 2),    # r0 = valor analógico (L @(3), R @(2))
                 mov_b(6, 7), cmp_hs(7, 0), movt(7),      # r7 = valor >= umbral de pulsado
                 add_imm(6, 1), mov_b(6, 6), cmp_hi(6, 0), movt(6)]   # r6 = valor > umbral de soltado
        if trig == "R":
            code += [add_imm(1, STATE_R_OFF)]
        code += [mov_b_r0(1, 2),                      # r0 = byte de estado (histéresis)
                 and_(0, 6), or_(6, 7)]               # r7 = pulsado = (>= alto) | (> bajo y estado)
        if trig == "L":
            code += [mov(7, 6), and_(5, 6),           # r6 = pulsado y sin Z en la tabla (-> E, bit 0)
                     xor_(6, 7),                      # r7 = pulsado y con Z en la tabla (-> Z, bit 8)
                     shll8(7), or_(6, 7)]             # r7 = máscara: Z si la tabla tiene Z, si no E
        code += [not_(7, 7), and_(7, 4)]              # crudo &= ~máscara (L: Z; R: C)
    code += [mov(4, 0),                               # r0 = crudo con L y R
             movw_inc(3, 5),                          # r5 = todas las fuentes
             mov(0, 4),                               # r4 = crudo
             or_(5, 0),                               # r0 = crudo | todas
             mov_imm(7, N_PAIRS),                     # contador
             movw_inc(3, 1),                          # L: r1 = fuente
             movw_inc(3, 6),                          #    r6 = salida
             tst(1, 4),                               #    T = pulsado
             bf(1),                                   #    no pulsado -> salta not/and
             not_(6, 6),
             and_(6, 0),                              #    res &= ~salida
             dt(7),
             bf(-9)]                                  #    -> L
    i_pool_ff = len(code); code.append(None)          # r1 = 0xFFFF0000 (pool)
    code += [or_(1, 0), mov_l_st(0, 15)]              # *(r15) = palabra
    i_pool_ret = len(code); code.append(None)         # r1 = destino (pool)
    code += [jmp(1), NOP]
    if len(code) % 2:
        code.append(NOP)                              # los literales van alineados a 4
    pool_base = len(code) * 2
    assert pool_base + 16 <= TAB_OFF
    holes = [i for i, c in enumerate(code) if c is None]
    def pc_disp(idx, lit_off):
        base = ((addr + idx * 2) & ~3) + 4
        d = addr + lit_off - base
        assert d >= 0 and d % 4 == 0 and d // 4 < 256
        return d // 4
    # literales: +0 tablas, +4 umbrales, +8 0xFFFF0000, +12 destino. Los huecos: 1 (r3), 8 (r6), el de R (r6), ff, ret.
    code[1] = mov_l_pc(3, pc_disp(1, pool_base))
    code[holes[1]] = mov_l_pc(6, pc_disp(holes[1], pool_base + 4))
    code[holes[2]] = mov_l_pc(6, pc_disp(holes[2], pool_base + 4))
    code[i_pool_ff] = mov_l_pc(1, pc_disp(i_pool_ff, pool_base + 8))
    code[i_pool_ret] = mov_l_pc(1, pc_disp(i_pool_ret, pool_base + 12))
    blob = b"".join(code)
    blob += struct.pack("<IIII", addr + TAB_OFF, THR_ADDR, 0xFFFF0000, CHEAT_ADDR if cheats else HOOK_RET)
    blob += bytes(TAB_OFF - len(blob))
    return blob, addr + TAB_OFF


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
        None,                          # +26  done: r1 = HOOK_RET (pool)
        jmp(1),                        # +28
        NOP,                           # +30
    ]
    code[0] = mov_l_pc(3, (32 - 4) // 4)
    code[13] = mov_l_pc(1, (36 - (((addr + 26) & ~3) + 4 - addr)) // 4)
    blob = b"".join(code)
    assert len(blob) == 32 and addr % 4 == 0
    blob += struct.pack("<II", CHEAT_RECORDS_ADDR, HOOK_RET)
    for a, v, k in records:
        blob += struct.pack("<II", a | k, v)
    return blob


def hook_patch(stub_addr=STUB_ADDR):
    """Bytes a escribir en HOOK_ADDR+2 (jmp @r1; nop) y en HOOK_POOL."""
    return {HOOK_ADDR + 2: jmp(1) + NOP, HOOK_POOL: struct.pack("<I", stub_addr)}


def build_patches(layouts_by_port, cheat_mask=0):
    """Parches {dirección: bytes}. Siempre 2 tablas (puertos A y B; C y D usan las mismas). cheat_mask != 0: variante con la
    rutina de cheats en CHEAT_ADDR. Los literales de gatillo del juego se neutralizan siempre (el stub ya trata L y R)."""
    stub, tab_addr = build_stub(cheats=bool(cheat_mask))
    tables = b"".join(table_for(layouts_by_port.get(p)) for p in range(2))
    assert TAB_OFF + len(tables) <= STUB_END - STUB_ADDR, "no cabe en el relleno de ceros"
    patches = dict(hook_patch())
    patches[STUB_ADDR] = stub + tables
    if cheat_mask:
        blob = build_cheat_routine(cheat_records(cheat_mask))
        assert CHEAT_ADDR + len(blob) <= CHEAT_END, "no cabe en el relleno de ceros"
        patches[CHEAT_ADDR] = blob
    for a in TRIG_LITERALS:
        patches[a] = TRIG_NEUTRAL
    return patches


ZERO_ZONES = ((STUB_ADDR, STUB_END), (CHEAT_ADDR, CHEAT_END))


def unpatch(img):
    """Revierte la capa sobre una imagen (bytearray): gancho, literales, gatillos y las dos zonas de ceros."""
    o = lambda a: a - LOAD_BASE
    img[o(HOOK_ADDR):o(HOOK_ADDR) + 6] = HOOK_ORIG
    img[o(HOOK_POOL):o(HOOK_POOL) + 4] = bytes.fromhex("0000ffff")
    for a, orig in TRIG_LITERALS.items():
        img[o(a):o(a) + 4] = orig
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
    for addr, data in build_patches(layouts_by_port).items():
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
    sub.add_parser("describe")
    args = ap.parse_args(argv)
    if args.cmd == "describe":
        for name, lay in LAYOUTS.items():
            print(name, lay)
        return 0
    if args.src == args.out:
        raise SystemExit("--out no puede ser --src: no se sobrescribe el original")
    lay = {i: (LAYOUTS[v] if v != "none" else None) for i, v in enumerate((args.p1, args.p2))}
    apply(args.src, args.out, lay)
    print("escrito", args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
