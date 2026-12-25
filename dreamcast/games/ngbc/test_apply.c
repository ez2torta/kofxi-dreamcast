/* apply_layer / layer_build_table de NGBC en el host, para test_ngbc.py.
 *   test_apply <track04> <salida> p <P1> <P2>          layouts del menú
 *   test_apply <track04> <salida> f <6 de P1> <6 de P2>  funciones por botón (como un CUSTOM) */
#define GAME_NGBC 1
#include <stdio.h>
#include <stdlib.h>
#include "../../loader/apply_layer.h"
int main(int c, char **v) {
    static unsigned char b[1396736], ref[1396736]; unsigned char fn[2][LAYER_N_BTN], t[2][LAYER_TABLE_SIZE];
    if (c != 6 && c != 16) return 5;
    FILE *f = fopen(v[1], "rb"); if (!f || fread(b, 1, sizeof b, f) != sizeof b) return 2; fclose(f);
    for (int p = 0; p < 2; p++) {
        if (v[3][0] == 'p') {
            int k = atoi(v[4 + p]); unsigned char chk[LAYER_TABLE_SIZE];
            memcpy(t[p], layer_tables[k], LAYER_TABLE_SIZE);
            layer_build_table(layer_preset_fn[k], chk);
            if (memcmp(chk, t[p], sizeof chk)) return 6;          /* la tabla del menú y la del editor deben coincidir */
        } else {
            for (int i = 0; i < LAYER_N_BTN; i++) fn[p][i] = (unsigned char)atoi(v[4 + p * LAYER_N_BTN + i]);
            layer_build_table(fn[p], t[p]);
        }
    }
    b[layer_edits[LAYER_N_EDITS - 1].addr - LAYER_LOAD_BASE] ^= 1; memcpy(ref, b, sizeof b);
    if (!apply_layer(b, (const unsigned char (*)[LAYER_TABLE_SIZE])t, 0) || memcmp(ref, b, sizeof b)) return 7;   /* rechaza sin escribir */
    b[layer_edits[LAYER_N_EDITS - 1].addr - LAYER_LOAD_BASE] ^= 1;
    if (apply_layer(b, (const unsigned char (*)[LAYER_TABLE_SIZE])t, 0)) return 3;
    if (!apply_layer(b, (const unsigned char (*)[LAYER_TABLE_SIZE])t, 0)) return 4;     /* la segunda vez debe rechazar */
    f = fopen(v[2], "wb"); fwrite(b, 1, sizeof b, f); fclose(f); return 0;
}
