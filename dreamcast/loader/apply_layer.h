/* Lógica de parcheo del juego en RAM (sin KOS: se prueba en el host). */
#pragma once
#include <string.h>
#include "game.h"
#include "madgear_opt.h"
#if HAVE_MADGEAR
#include "madgear_data.h"
#endif

/* Tabla de puerto (32 B, u16 LE) desde una asignación botón -> función (LAYER_FN_DEFAULT = sin cambio).
 * Mismo formato que layer.py table_for; se comprueba en el host contra el modelo de referencia. */
static void layer_build_table(const unsigned char fn[LAYER_N_BTN], unsigned char *out) {
    unsigned short w[LAYER_TABLE_SIZE / 2];
    unsigned n = 0, allsrc = LAYER_COIN_ALWAYS ? LAYER_COIN_BIT : 0;
    memset(w, 0, sizeof w);
    for (unsigned i = 0; i < LAYER_N_BTN; i++) {
        if (fn[i] >= LAYER_FN_DEFAULT) continue;
        allsrc |= layer_btn_src[i];
        if (layer_fn_out[fn[i]] == LAYER_COIN_BIT) allsrc |= LAYER_COIN_BIT;   /* el bit D del crudo se fuerza a 1 (como layer.py) */
        w[1 + 2 * n] = layer_btn_src[i];
        w[2 + 2 * n] = layer_fn_out[fn[i]];
        n++;
    }
    w[0] = (unsigned short)allsrc;
    for (unsigned i = 0; i < LAYER_TABLE_SIZE / 2; i++) {
        out[2 * i] = (unsigned char)w[i];
        out[2 * i + 1] = (unsigned char)(w[i] >> 8);
    }
}

#ifdef LAYER_N_EDITS
/* Capa por zonas (NGBC): cada una con sus bytes nuevos y la suma FNV-1a de lo que debe haber antes. La moneda y el reset van siempre y no
 * hay cheats (cheat_mask se ignora). 0 = aplicado, -1 = el juego no es el esperado (NO se escribe nada). */
static unsigned layer_fnv(const unsigned char *p, unsigned n) {
    unsigned v = 0x811c9dc5u;
    while (n--) v = (v ^ *p++) * 0x01000193u;
    return v;
}
static int apply_layer(unsigned char *img, const unsigned char tables[2][LAYER_TABLE_SIZE], unsigned cheat_mask) {
    (void)cheat_mask;
    for (unsigned i = 0; i < LAYER_N_EDITS; i++)
        if (layer_fnv(img + (layer_edits[i].addr - LAYER_LOAD_BASE), layer_edits[i].len) != layer_edits[i].old_fnv) return -1;
    for (unsigned i = 0; i < LAYER_N_EDITS; i++)
        memcpy(img + (layer_edits[i].addr - LAYER_LOAD_BASE), layer_new + layer_edits[i].off, layer_edits[i].len);
    memcpy(img + (LAYER_TABLES_ADDR - LAYER_LOAD_BASE), tables, 2 * LAYER_TABLE_SIZE);
    return 0;
}
#else
/* 1 si alguna de las dos tablas tiene la moneda como salida de un par (palabras 2, 4, ... de la tabla). */
static int layer_tables_have_coin(const unsigned char tables[2][LAYER_TABLE_SIZE]) {
    for (int p = 0; p < 2; p++)
        for (unsigned i = 0; i < LAYER_N_PAIRS; i++) {
            unsigned o = 4 + 4 * i;
            if ((unsigned)(tables[p][o] | tables[p][o + 1] << 8) == LAYER_COIN_BIT) return 1;
        }
    return 0;
}

/* Dirección del literal 0xA0600280 que carga el `mov.l @(d,PC),r1` más cercano por detrás de LAYER_COIN_INSN, o 0 si el juego no es
 * el esperado (la instrucción no es la constante del port, no hay carga de r1 en los 64 B anteriores o su literal es otro).
 * Mismo criterio que layer.py find_coin_pool. */
static unsigned layer_find_coin_pool(const unsigned char *img) {
#define RD16(a) ((unsigned)(img[(a) - LAYER_LOAD_BASE] | img[(a) - LAYER_LOAD_BASE + 1] << 8))
    if (memcmp(img + (LAYER_COIN_INSN - LAYER_LOAD_BASE), layer_coin_insn_dc, 2)) return 0;
    for (unsigned a = LAYER_COIN_INSN - 2; a >= LAYER_COIN_INSN - LAYER_COIN_SCAN; a -= 2) {
        unsigned op = RD16(a);
        if ((op & 0xff00) == 0xd100) {
            unsigned pool = ((a + 4) & ~3u) + (op & 0xff) * 4;
            if (pool + 4 > LAYER_LOAD_BASE + LAYER_PAYLOAD_LEN) return 0;
            const unsigned char *q = img + (pool - LAYER_LOAD_BASE);
            unsigned v = q[0] | q[1] << 8 | q[2] << 16 | (unsigned)q[3] << 24;
            return v == LAYER_COIN_REG ? pool : 0;
        }
    }
    return 0;
#undef RD16
}

/* Registros de cheats para una máscara (bit i = cheat i): mismo (dirección|tipo) se combinan con OR.
 * Devuelve cuántos; out[n] = {dirección|tipo, valor}. Mismo resultado que layer.py cheat_records. */
static unsigned layer_cheat_records(unsigned mask, unsigned out[LAYER_CHEAT_MAX_RECORDS][2]) {
    unsigned n = 0;
    for (unsigned r = 0; r < LAYER_N_CHEAT_RECS; r++) {
        if (!(mask >> layer_cheat_recs[r][0] & 1)) continue;
        unsigned j;
        for (j = 0; j < n; j++)
            if (out[j][0] == layer_cheat_recs[r][1]) { out[j][1] |= layer_cheat_recs[r][2]; break; }
        if (j == n) {
            if (n >= LAYER_CHEAT_MAX_RECORDS) return 0xffffffffu;
            out[n][0] = layer_cheat_recs[r][1]; out[n][1] = layer_cheat_recs[r][2]; n++;
        }
    }
    return n;
}

/* Parchea la copia en RAM alta. tables = tabla por puerto 0 y 1 (C y D usan las de A y B). El stub trata L y R como Z y C y se
 * neutralizan los cuatro literales del juego que los convertían en E. cheat_mask != 0: variante del stub que encadena a la rutina
 * de cheats por frame. La rutina de reset (START+A+B+X+Y 1 s) va siempre, aun con todo en STOCK. 0 = aplicado, -1 = el juego no es el esperado (NO se escribe nada). */
static int apply_layer(unsigned char *img, const unsigned char tables[2][LAYER_TABLE_SIZE], unsigned cheat_mask) {
    unsigned recs[LAYER_CHEAT_MAX_RECORDS][2];
    unsigned nrec = cheat_mask ? layer_cheat_records(cheat_mask, recs) : 0;
    if (nrec == 0xffffffffu) return -1;
    int coin = layer_tables_have_coin(tables);
    unsigned coin_pool = 0;
    if (coin && !(coin_pool = layer_find_coin_pool(img))) return -1;
#define AT(a) (img + ((a) - LAYER_LOAD_BASE))
    static const unsigned char pool_orig[4] = {0x00, 0x00, 0xff, 0xff};
    if (memcmp(AT(LAYER_HOOK_ADDR), layer_hook_orig, sizeof layer_hook_orig)) return -1;
    if (memcmp(AT(LAYER_HOOK_POOL), pool_orig, 4)) return -1;
    for (unsigned a = LAYER_STUB_ADDR; a < LAYER_STUB_END; a++) if (*AT(a)) return -1;
    if (cheat_mask)
        for (unsigned a = LAYER_CHEAT_ADDR; a < LAYER_CHEAT_END; a++) if (*AT(a)) return -1;
    for (unsigned a = LAYER_RESET_ADDR; a < LAYER_RESET_ADDR + sizeof layer_reset_code; a++) if (*AT(a)) return -1;
    if (coin)
        for (unsigned a = LAYER_COIN_ADDR; a < LAYER_COIN_END; a++) if (*AT(a)) return -1;
    if (coin && memcmp(AT(LAYER_LIMIT_ADDR - sizeof layer_limit_stub), layer_limit_stub, sizeof layer_limit_stub)) return -1;
    for (unsigned i = 0; i < LAYER_N_TRIG; i++)
        if (memcmp(AT(layer_trig_addr[i]), layer_trig_orig + 4 * i, 4)) return -1;
    memcpy(AT(LAYER_RESET_ADDR), layer_reset_code, sizeof layer_reset_code);     /* su estado (LAYER_RESET_STATE) ya está a 0 */
    if (coin)       /* el stub salta a la rutina de moneda, que encadena a los cheats o al juego */
        memcpy(AT(LAYER_STUB_ADDR), layer_stub_coin, sizeof layer_stub_coin);
    else
        memcpy(AT(LAYER_STUB_ADDR), cheat_mask ? layer_stub_cheat : layer_stub,
               cheat_mask ? sizeof layer_stub_cheat : sizeof layer_stub);
    if (coin) {
        memcpy(AT(LAYER_LIMIT_ADDR), layer_limit_code, sizeof layer_limit_code);     /* pulso de moneda acotado */
        const unsigned char *code = cheat_mask ? layer_coin_code_cheat : layer_coin_code;
        memcpy(AT(LAYER_COIN_ADDR), code, sizeof layer_coin_code);
        memset(AT(LAYER_COIN_WORD), 0, 4);
        *AT(LAYER_COIN_WORD) = LAYER_COIN_IDLE;                 /* sin moneda */
        for (int b = 0; b < 4; b++) *AT(coin_pool + b) = (unsigned char)(LAYER_COIN_WORD >> (8 * b));   /* el juego lee ese byte */
        memcpy(AT(LAYER_COIN_INSN), layer_coin_insn_aw, 2);     /* mov.b @r1,r0 */
    }
    for (int p = 0; p < 2; p++)
        memcpy(AT(LAYER_TABLES_ADDR + p * LAYER_TABLE_SIZE), tables[p], LAYER_TABLE_SIZE);
    if (cheat_mask) {
        memcpy(AT(LAYER_CHEAT_ADDR), layer_cheat_code, sizeof layer_cheat_code);
        for (unsigned i = 0; i < nrec; i++)
            for (int b = 0; b < 8; b++) {      /* little-endian: dirección|tipo, valor */
                unsigned v = recs[i][b >> 2];
                *AT(LAYER_CHEAT_RECORDS_ADDR + i * 8 + b) = (unsigned char)(v >> (8 * (b & 3)));
            }
    }
    static const unsigned char trig_neutral[4] = {0xff, 0xff, 0xff, 0xff};
    for (unsigned i = 0; i < LAYER_N_TRIG; i++) memcpy(AT(layer_trig_addr[i]), trig_neutral, 4);
    memcpy(AT(LAYER_HOOK_PATCH_ADDR), layer_hook_patch, sizeof layer_hook_patch);
    memcpy(AT(LAYER_HOOK_POOL), layer_pool_patch, sizeof layer_pool_patch);
    return 0;
}

#endif  /* LAYER_N_EDITS */

/* Mad Gear + rematch rápido v11 (madgear_data.h, generado por gen_madgear_data.py): delta de 904 B en 19 tramos (incluye el contador de daño del combo) sobre el juego
 * original. Comprueba TODOS los bytes esperados antes de escribir; 0 = aplicado, -1 = el juego no es el original (NO se escribe nada;
 * también si ya es Mad Gear). Los tramos no solapan con la capa de botones (lo comprueba test_builder.py). */
static int apply_madgear(unsigned char *img) {
#if HAVE_MADGEAR
    for (unsigned r = 0; r < MG_N_RECS; r++)
        if (memcmp(img + (mg_recs[r][0] - LAYER_LOAD_BASE), mg_old + mg_recs[r][2], mg_recs[r][1])) return -1;
    for (unsigned r = 0; r < MG_N_RECS; r++)
        memcpy(img + (mg_recs[r][0] - LAYER_LOAD_BASE), mg_new + mg_recs[r][2], mg_recs[r][1]);
    return 0;
#else
    (void)img;
    return -1;
#endif
}

/* Toggle de la música (gdrom_driver.S, bloque intro_blk = {magic 'INTR', sel, lo, hi, delta1, delta2}): el builder deja lo/hi/delta1 y
 * sel = 0; aquí solo se escribe sel (1 = ARRANGE). sel 0 no escribe nada. -1 si el bloque no es el esperado (otro driver, otra imagen) o
 * sel está fuera de rango; en ese caso no se escribe nada. */
#define INTRO_BLK_ADDR 0x8c03f1b0u
#define INTRO_MAGIC    0x52544e49u
static int apply_intro(unsigned char *img, int sel) {
    unsigned char *b = img + (INTRO_BLK_ADDR - LAYER_LOAD_BASE);
    unsigned w[6];
    memcpy(w, b, sizeof w);
    if (w[0] != INTRO_MAGIC || w[1] != 0 || !w[2] || w[3] <= w[2] || !w[4] || sel < 0 || sel > 1) return -1;
    if (sel) { w[1] = (unsigned)sel; memcpy(b + 4, &w[1], 4); }
    return 0;
}
