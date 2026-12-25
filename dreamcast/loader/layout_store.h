/* Formato del archivo de la VMU con los layouts personalizados (sin KOS: se prueba en el host).
 *
 *   0..3  "KFXL"     magic
 *   4     versión (5: con hotkeys y COIN). La 1 (NONE = 5, STOCK = 6) se convierte al leer; las 2 a 4 son de otra rama y se rechazan
 *   5     LAYER_N_LAYOUTS   si cambia la lista de predefinidos, el archivo viejo se descarta
 *   6     N_CUSTOM
 *   7     choice[0]  8  choice[1]
 *   9..   N_CUSTOM * LAYER_N_BTN bytes (función por botón, LAYER_FN_DEFAULT = STOCK)
 *   fin-2 suma de 16 bits (LE) de todos los bytes anteriores
 *
 * La VMU guarda los archivos en bloques de 512 B: vmufs_read devuelve 512, no 23, y vmufs_write rellena hasta 512
 * leyendo desde el buffer que se le da. Por eso el archivo se escribe como un bloque completo (LS_FILE_SIZE, resto en
 * ceros) y al leer se acepta cualquier largo múltiplo de 512 >= LS_SIZE: manda el checksum de los primeros LS_SIZE bytes.
 * Un archivo corrupto, de otra versión o con valores fuera de rango se rechaza entero. */
#pragma once
#include <string.h>
#include "layer_data.h"

#define N_CUSTOM 2
#define N_CHOICE (LAYER_N_LAYOUTS + N_CUSTOM)
#define LS_VERSION 5
#define LS_FILENAME "KOFXILAYOUT"
#define LS_HDR 9
#define LS_SIZE (LS_HDR + N_CUSTOM * LAYER_N_BTN + 2)
#define LS_FILE_SIZE 512                 /* un bloque de VMU */

static inline unsigned ls_sum(const unsigned char *b, unsigned n) {
    unsigned s = 0;
    for (unsigned i = 0; i < n; i++) s += b[i];
    return s & 0xffff;
}
static inline void ls_pack(const int choice[2], const unsigned char custom[N_CUSTOM][LAYER_N_BTN], unsigned char *out) {
    memcpy(out, "KFXL", 4);
    out[4] = LS_VERSION; out[5] = LAYER_N_LAYOUTS; out[6] = N_CUSTOM;
    out[7] = (unsigned char)choice[0]; out[8] = (unsigned char)choice[1];
    for (int i = 0; i < N_CUSTOM; i++) memcpy(out + LS_HDR + i * LAYER_N_BTN, custom[i], LAYER_N_BTN);
    unsigned s = ls_sum(out, LS_SIZE - 2);
    out[LS_SIZE - 2] = (unsigned char)s; out[LS_SIZE - 1] = (unsigned char)(s >> 8);
}
/* 1 = válido y cargado; 0 = rechazado (choice y custom no se tocan). */
static inline int ls_unpack(const unsigned char *in, int n, int choice[2], unsigned char custom[N_CUSTOM][LAYER_N_BTN]) {
    if (!in || n < LS_SIZE || n > 4096 || n % 512 || memcmp(in, "KFXL", 4) || (in[4] != LS_VERSION && in[4] != 1) || in[5] != LAYER_N_LAYOUTS || in[6] != N_CUSTOM) return 0;
    if (ls_sum(in, LS_SIZE - 2) != (unsigned)(in[LS_SIZE - 2] | (in[LS_SIZE - 1] << 8))) return 0;
    if (in[7] >= N_CHOICE || in[8] >= N_CHOICE) return 0;
    unsigned char fn[N_CUSTOM * LAYER_N_BTN];
    for (int i = 0; i < N_CUSTOM * LAYER_N_BTN; i++) {
        unsigned char f = in[LS_HDR + i];
        if (in[4] == 1) f = f < 5 ? f : f == 5 ? LAYER_FN_NONE : f == 6 ? LAYER_FN_DEFAULT : 255;
        if (f > LAYER_FN_DEFAULT) return 0;
        fn[i] = f;
    }
    choice[0] = in[7]; choice[1] = in[8];
    for (int i = 0; i < N_CUSTOM; i++) memcpy(custom[i], fn + i * LAYER_N_BTN, LAYER_N_BTN);
    return 1;
}
