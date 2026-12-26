/* Pruebas en el host del formato de la VMU (layout_store.h). Sale con 0 si todo pasa.
 * Todo pasa por un bloque de 512 B con el resto en ceros, que es lo que escribe y devuelve KOS. */
#include <stdio.h>
#include <stdlib.h>
#include "layout_store.h"
static int fails;
#define CHECK(c, msg) do { if (!(c)) { printf("FALLA: %s\n", msg); fails++; } } while (0)

static void to_file(const unsigned char *blob, unsigned char *f) { memset(f, 0, LS_FILE_SIZE); memcpy(f, blob, LS_SIZE); }
static void fix_sum(unsigned char *f) { unsigned s = ls_sum(f, LS_SIZE - 2); f[LS_SIZE - 2] = (unsigned char)s; f[LS_SIZE - 1] = (unsigned char)(s >> 8); }
/* intenta cargar f; devuelve 1 si lo aceptó. Comprueba además que un rechazo no toca el destino. */
static int try_load(const unsigned char *f, int n, int *want_ch, unsigned char want_cu[N_CUSTOM][LAYER_N_BTN]) {
    int c[2] = {-7, -7}; unsigned char u[N_CUSTOM][LAYER_N_BTN]; memset(u, 0xee, sizeof u);
    int ok = ls_unpack(f, n, c, u);
    if (ok) return c[0] == want_ch[0] && c[1] == want_ch[1] && !memcmp(u, want_cu, sizeof u) ? 1 : -1;
    if (c[0] != -7 || c[1] != -7 || u[0][0] != 0xee || u[N_CUSTOM - 1][LAYER_N_BTN - 1] != 0xee) return -2;  /* tocó el destino */
    return 0;
}

int main(void) {
    int ch[2] = {1, LAYER_N_LAYOUTS + 1};
    unsigned char cu[N_CUSTOM][LAYER_N_BTN], blob[LS_SIZE], f[LS_FILE_SIZE], t[LS_FILE_SIZE];
    for (int i = 0; i < N_CUSTOM; i++) for (int j = 0; j < LAYER_N_BTN; j++) cu[i][j] = (unsigned char)((i * 3 + j) % (LAYER_FN_DEFAULT + 1));
    ls_pack(ch, cu, blob); to_file(blob, f);

    CHECK(try_load(f, LS_FILE_SIZE, ch, cu) == 1, "ida y vuelta por un bloque de 512 B");
    CHECK(try_load(f, LS_SIZE, ch, cu) == 0, "23 B sueltos (la VMU nunca devuelve eso)");
    CHECK(try_load(f, LS_FILE_SIZE - 1, ch, cu) == 0, "largo no múltiplo de 512");
    CHECK(try_load(f, 0, ch, cu) == 0, "vacío");
    CHECK(try_load(NULL, 0, ch, cu) == 0, "NULL");
    CHECK(try_load(f, 4608, ch, cu) == 0, "demasiado grande");

    /* un bit alterado en cualquiera de los LS_SIZE bytes se rechaza sin tocar el destino */
    int bad = 0;
    for (int i = 0; i < LS_SIZE; i++) for (int bit = 0; bit < 8; bit++) {
        memcpy(t, f, sizeof t); t[i] ^= (unsigned char)(1 << bit);
        if (try_load(t, LS_FILE_SIZE, ch, cu) != 0) bad++;
    }
    CHECK(bad == 0, "ningún bit alterado (23 bytes x 8) se acepta");

    /* el relleno posterior no cuenta: ni basura ni ceros */
    memcpy(t, f, sizeof t); memset(t + LS_SIZE, 0xa5, sizeof t - LS_SIZE);
    CHECK(try_load(t, LS_FILE_SIZE, ch, cu) == 1, "relleno con basura tras el checksum");

    /* valores inválidos pero con checksum correcto: los rechaza la validación de rango, no el checksum */
    memcpy(t, f, sizeof t); t[7] = N_CHOICE; fix_sum(t);
    CHECK(try_load(t, LS_FILE_SIZE, ch, cu) == 0, "choice fuera de rango");
    memcpy(t, f, sizeof t); t[8] = 255; fix_sum(t);
    CHECK(try_load(t, LS_FILE_SIZE, ch, cu) == 0, "choice[1] fuera de rango");
    memcpy(t, f, sizeof t); t[LS_HDR] = LAYER_FN_DEFAULT + 1; fix_sum(t);
    CHECK(try_load(t, LS_FILE_SIZE, ch, cu) == 0, "función inválida");
    memcpy(t, f, sizeof t); t[5] = LAYER_N_LAYOUTS + 1; fix_sum(t);
    CHECK(try_load(t, LS_FILE_SIZE, ch, cu) == 0, "otra lista de predefinidos");
    for (int v = 0; v < 256; v++) {
        if (v == LS_VERSION || v == 1) continue;
        memcpy(t, f, sizeof t); t[4] = (unsigned char)v; fix_sum(t);
        CHECK(try_load(t, LS_FILE_SIZE, ch, cu) == 0, "otra versión");
    }
#ifdef LS_V1_CUSTOM_ONLY
    /* versión 1 de ngbc-dreamcast: byte 5 a 0, choice = slot CUSTOM, funciones hasta NONE */
    int v1ch[2] = {LAYER_N_LAYOUTS + 1, LAYER_N_LAYOUTS};
    unsigned char old[N_CUSTOM][LAYER_N_BTN];
    memcpy(t, f, sizeof t); t[4] = 1; t[5] = 0; t[7] = 1; t[8] = 0;
    for (int i = 0; i < N_CUSTOM; i++) for (int j = 0; j < LAYER_N_BTN; j++)
        t[LS_HDR + i * LAYER_N_BTN + j] = old[i][j] = (unsigned char)((i * LAYER_N_BTN + j) % (LAYER_FN_NONE + 1));
    fix_sum(t);
    CHECK(try_load(t, LS_FILE_SIZE, v1ch, old) == 1, "versión 1 de ngbc-dreamcast convertida");
    t[7] = N_CUSTOM; fix_sum(t);
    CHECK(try_load(t, LS_FILE_SIZE, v1ch, old) == 0, "versión 1 con slot inexistente");
    t[7] = 1; t[LS_HDR] = LAYER_FN_DEFAULT; fix_sum(t);
    CHECK(try_load(t, LS_FILE_SIZE, v1ch, old) == 0, "versión 1 con función inexistente");
#else
    /* versión 1 (NONE = 5, STOCK = 6): se convierte sin perder los CUSTOM guardados */
    static const unsigned char v1[7] = {0, 1, 2, 3, 4, LAYER_FN_NONE, LAYER_FN_DEFAULT};
    unsigned char old[N_CUSTOM][LAYER_N_BTN];
    memcpy(t, f, sizeof t); t[4] = 1;
    for (int i = 0; i < N_CUSTOM; i++) for (int j = 0; j < LAYER_N_BTN; j++) {
        int o = (i * LAYER_N_BTN + j) % 7;
        t[LS_HDR + i * LAYER_N_BTN + j] = (unsigned char)o; old[i][j] = v1[o];
    }
    fix_sum(t);
    CHECK(try_load(t, LS_FILE_SIZE, ch, old) == 1, "versión 1 convertida");
    t[LS_HDR] = 7; fix_sum(t);
    CHECK(try_load(t, LS_FILE_SIZE, ch, old) == 0, "versión 1 con función inexistente");
#endif
    memcpy(t, f, sizeof t); t[6] = N_CUSTOM + 1; fix_sum(t);
    CHECK(try_load(t, LS_FILE_SIZE, ch, cu) == 0, "otro número de slots");

    CHECK(LS_SIZE <= LS_FILE_SIZE && sizeof LS_FILENAME - 1 <= 12, "cabe en 1 bloque y el nombre en 12 caracteres");
    if (fails) printf("%d fallas\n", fails); else printf("OK: formato de VMU (%d B útiles en 1 bloque de %d)\n", LS_SIZE, LS_FILE_SIZE);
    return fails != 0;
}
