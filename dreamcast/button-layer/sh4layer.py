"""Piezas comunes de las capas de botones (KOF XI: layer.py; NGBC: ../games/ngbc/layer.py): botones, funciones, ensamblador SH-4 mínimo
y el stub que trata los gatillos y aplica la tabla. Los dos juegos usan la misma librería de Sammy, así que el stub es el mismo código:
solo cambian las direcciones."""
import struct

TABLE_SIZE = 32
N_PAIRS = 6
STATE_R_OFF = 0x18              # el estado de R está 0x18 bytes después del de L
COIN_BIT = 1 << 11
COIN_PULSE = 8                  # lecturas del mando que dura el pulso de moneda (~130 ms); el juego da COIN ERROR pasado ~1 s
LIMIT_COUNTERS = 48             # los contadores (un byte por hueco: 0, 6, 12, 18) van a esta distancia del limitador
LIMIT_LEN = 68
BTN = ["A", "B", "X", "Y", "C", "Z"]            # orden del editor y de web_cfg
# Funciones en el orden del editor; si cambia, subir la versión de layout_store.h y de web_cfg (menu_draw.h, web/core.js)
FUNCS = ["LP", "HP", "LK", "HK", "E", "HP+LP", "HK+LK", "LP+LK", "HP+HK", "COIN", "NONE"]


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
def bt_(at, to): return w(0x8900 | (((to - at - 4) // 2) & 0xFF))
def bf_(at, to): return w(0x8B00 | (((to - at - 4) // 2) & 0xFF))
def shlr16(n):  return w(0x4029 | n << 8)
def sub(m, n):  return w(0x3008 | n << 8 | m << 4)
def mov_l_ld(m, n): return w(0x6002 | n << 8 | m << 4)            # mov.l @Rm,Rn
def stc_sr(n):  return w(0x0002 | n << 8)
def ldc_sr(n):  return w(0x400E | n << 8)
def or_imm(i):  return w(0xCB00 | (i & 0xFF))                     # or #i,R0
def shll8(n):   return w(0x4018 | n << 8)
def shlr8(n):   return w(0x4019 | n << 8)
def cmp_hs(m, n): return w(0x3002 | n << 8 | m << 4)              # T = Rn >= Rm (sin signo)
def cmp_hi(m, n): return w(0x3006 | n << 8 | m << 4)              # T = Rn > Rm (sin signo)
def mov_b(m, n): return w(0x6000 | n << 8 | m << 4)               # mov.b @Rm,Rn (con extensión de signo)
def mov_w(m, n): return w(0x6001 | n << 8 | m << 4)               # mov.w @Rm,Rn
def mov_b_r0(m, d): return w(0x8400 | m << 4 | d)                 # mov.b @(d,Rm),R0
def add_imm(n, i): return w(0x7000 | n << 8 | (i & 0xFF))
def xor_(m, n): return w(0x200A | n << 8 | m << 4)
def bt(disp):   return w(0x8900 | (disp & 0xFF))
def cmp_eq(m, n): return w(0x3000 | n << 8 | m << 4)              # T = Rn == Rm
def mov_b_st(m, n): return w(0x2000 | n << 8 | m << 4)            # mov.b Rm,@Rn
def tst_imm(i): return w(0xC800 | (i & 0xFF))                     # tst #i,R0
NOP = w(0x0009)


def pc_disp(addr, idx, lit_off):
    """Desplazamiento de `mov.l @(d,PC),Rn` en la instrucción idx (código en addr) hacia un literal en addr + lit_off."""
    base = ((addr + idx * 2) & ~3) + 4
    d = addr + lit_off - base
    assert d >= 0 and d % 4 == 0 and d // 4 < 256
    return d // 4


def build_stub(addr, tab_off, thr_addr, dest):
    """Devuelve (bytes del stub+literales, dirección de las tablas).

    Orden: (1) elige la tabla del jugador (hueco & 2); (2) gatillos: L -> Z y R -> C, con la histéresis del juego;
    (3) remapeo por tabla; (4) deja la palabra en @r15 y salta a dest (el último literal).
    thr_addr: umbrales y estados de los gatillos en la RAM del juego. Las tablas van a addr + tab_off.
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
    assert pool_base + 16 <= tab_off
    holes = [i for i, c in enumerate(code) if c is None]
    # literales: +0 tablas, +4 umbrales, +8 0xFFFF0000, +12 destino. Los huecos: 1 (r3), 8 (r6), el de R (r6), ff, ret.
    code[1] = mov_l_pc(3, pc_disp(addr, 1, pool_base))
    code[holes[1]] = mov_l_pc(6, pc_disp(addr, holes[1], pool_base + 4))
    code[holes[2]] = mov_l_pc(6, pc_disp(addr, holes[2], pool_base + 4))
    code[i_pool_ff] = mov_l_pc(1, pc_disp(addr, i_pool_ff, pool_base + 8))
    code[i_pool_ret] = mov_l_pc(1, pc_disp(addr, i_pool_ret, pool_base + 12))
    blob = b"".join(code)
    blob += struct.pack("<IIII", addr + tab_off, thr_addr, 0xFFFF0000, dest)
    blob += bytes(tab_off - len(blob))
    return blob, addr + tab_off


def build_coin_limit(addr, dest):
    """Limitador de la moneda, entre el stub y la rutina de moneda: deja pasar COIN_PULSE lecturas seguidas con el bit 11 pulsado y después
    lo suelta en r0, hasta que se suelte el botón. Así mantenerlo apretado mete una sola moneda y no salta COIN ERROR.
    Entra y sale con la palabra en r0 y el hueco en @(8,r15); no toca r2 ni r3."""
    code = [mov_l_disp(1, 15, 2),                       #  0 r1 = hueco
            mov_l_pc(4, pc_disp(addr, 1, 40)),          #  2 r4 = &contadores
            add(1, 4), mov_imm(6, 8), shll8(6),         #  4 r4 += hueco; r6 = 0x0800
            mov_imm(5, 0), tst(6, 0),                   # 10 T = pulsada
            bf_(14, 30),                                # 14 suelta -> contador = 0
            mov_b(4, 5), mov_imm(7, COIN_PULSE),        # 16
            cmp_hs(7, 5), bf_(22, 28),                  # 20 T = pulso agotado
            or_(6, 0), add_imm(5, -1),                  # 24 suelta el bit y deja el contador como estaba
            add_imm(5, 1),                              # 28
            mov_b_st(5, 4),                             # 30
            mov_l_pc(1, pc_disp(addr, 16, 44)),         # 32
            jmp(1), NOP, NOP]                           # 34
    blob = b"".join(code) + struct.pack("<II", addr + LIMIT_COUNTERS, dest)
    blob += bytes(LIMIT_LEN - len(blob))
    assert addr % 4 == 0 and len(blob) == LIMIT_LEN
    return blob

