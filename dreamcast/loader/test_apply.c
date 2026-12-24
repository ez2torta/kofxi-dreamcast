/* Prueba en el host de apply_layer / layer_build_table.
 *   test_apply madgear <in> <out>                      solo apply_madgear
 *   test_apply intro <in> <out> <sel>                  solo apply_intro
 *   test_apply table <fn0..fn5>                        imprime la tabla generada en hex
 *   test_apply patch <in> <out> <p1> <p2> [mascara]   tablas de los predefinidos (p = índice en el menú)
 *   test_apply patchfn <in> <out> <mascara> <fn0..fn5 de P1> <fn0..fn5 de P2> [mg]   tablas armadas con layer_build_table; mg = aplica Mad Gear antes */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "apply_layer.h"
int main(int argc, char **argv) {
    if (argc >= 8 && !strcmp(argv[1], "table") == 0 && 0) return 2;
    if (argc >= 8 && !strcmp(argv[1], "table")) {
        unsigned char fn[LAYER_N_BTN], t[LAYER_TABLE_SIZE];
        for (int i = 0; i < LAYER_N_BTN; i++) fn[i] = (unsigned char)atoi(argv[2 + i]);
        layer_build_table(fn, t);
        for (int i = 0; i < LAYER_TABLE_SIZE; i++) printf("%02x", t[i]);
        printf("\n"); return 0;
    }
    if (argc == 4 && !strcmp(argv[1], "madgear")) {
        FILE *f = fopen(argv[2], "rb"); unsigned char *b = malloc(LAYER_PAYLOAD_LEN + 4096);
        size_t n = fread(b, 1, LAYER_PAYLOAD_LEN + 4096, f); fclose(f);
        if (n < LAYER_PAYLOAD_LEN) return 3;
        int r = apply_madgear(b);
        f = fopen(argv[3], "wb"); fwrite(b, 1, n, f); fclose(f);
        printf("apply_madgear=%d\n", r); return r < 0 ? 1 : 0;
    }
    if (argc == 5 && !strcmp(argv[1], "intro")) {
        FILE *f = fopen(argv[2], "rb"); unsigned char *b = malloc(LAYER_PAYLOAD_LEN + 4096);
        size_t n = fread(b, 1, LAYER_PAYLOAD_LEN + 4096, f); fclose(f);
        if (n < LAYER_PAYLOAD_LEN) return 3;
        int r = apply_intro(b, atoi(argv[4]));
        f = fopen(argv[3], "wb"); fwrite(b, 1, n, f); fclose(f);
        printf("apply_intro=%d\n", r); return r < 0 ? 1 : 0;
    }
    if ((argc == 17 || (argc == 18 && !strcmp(argv[17], "mg"))) && !strcmp(argv[1], "patchfn")) {
        FILE *f = fopen(argv[2], "rb"); unsigned char *b = malloc(LAYER_PAYLOAD_LEN + 4096);
        size_t n = fread(b, 1, LAYER_PAYLOAD_LEN + 4096, f); fclose(f);
        if (n < LAYER_PAYLOAD_LEN) return 3;
        unsigned char t[2][LAYER_TABLE_SIZE], fn[LAYER_N_BTN];
        for (int p = 0; p < 2; p++) {
            for (int i = 0; i < LAYER_N_BTN; i++) fn[i] = (unsigned char)atoi(argv[5 + p * LAYER_N_BTN + i]);
            layer_build_table(fn, t[p]);
        }
        if (argc == 18 && apply_madgear(b) < 0) { printf("apply_madgear=-1\n"); return 1; }
        int r = apply_layer(b, t, (unsigned)strtoul(argv[4], 0, 0));
        f = fopen(argv[3], "wb"); fwrite(b, 1, n, f); fclose(f);
        printf("apply_layer=%d\n", r); return r < 0 ? 1 : 0;
    }
    if (argc >= 6 && !strcmp(argv[1], "patch")) {
        FILE *f = fopen(argv[2], "rb"); unsigned char *b = malloc(LAYER_PAYLOAD_LEN + 4096);
        size_t n = fread(b, 1, LAYER_PAYLOAD_LEN + 4096, f); fclose(f);
        if (n < LAYER_PAYLOAD_LEN) return 3;
        unsigned char t[2][LAYER_TABLE_SIZE];
        for (int p = 0; p < 2; p++) memcpy(t[p], layer_tables[atoi(argv[4 + p])], LAYER_TABLE_SIZE);
        int r = apply_layer(b, t, argc > 6 ? (unsigned)strtoul(argv[6], 0, 0) : 0);
        f = fopen(argv[3], "wb"); fwrite(b, 1, n, f); fclose(f);
        printf("apply_layer=%d\n", r); return r < 0 ? 1 : 0;
    }
    return 2;
}
