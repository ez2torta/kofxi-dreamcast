/* Carga y guardado de los layouts en la VMU (sin KOS en el host: test_vmu.c simula las tarjetas).
 * Quien incluye define antes lo de menu_draw.h y la API de KOS: maple_device_t (port, unit), maple_enum_type,
 * MAPLE_FUNC_MEMCARD, vmufs_read, vmufs_write, VMUFS_OVERWRITE y thd_sleep.
 *
 * No se guarda ningún puntero a la VMU: se vuelven a enumerar en cada operación. La ranura puede cambiar con el menú
 * abierto (otra VMU, otro mando) y un puntero viejo daba «VMU SAVE FAILED (-1)». */
#pragma once
#include <stdlib.h>
#include <string.h>
#include "menu_draw.h"

#define VMU_MAX 8                             /* 4 puertos x 2 ranuras */
#define VMUFS_E_NOSPACE (-7)                  /* vmufs_write de KOS: sin bloques libres */

static int vmu_pref = -1;                     /* ranura (puerto * 8 + unidad) de la última lectura/escritura */
static unsigned char saved_blob[LS_SIZE];     /* lo último leído o guardado; al empezar, los valores por defecto */
static int vmu_failed;                        /* 1 = el último vmu_save no pudo escribir */

static void vmu_set(const char *s, unsigned col) { snprintf(vmu_status, sizeof vmu_status, "%s", s); vmu_status_col = col; }
static int vmu_slot(const maple_device_t *d) { return d->port * 8 + d->unit; }
static int vmu_list(maple_device_t **out) {   /* orden de KOS: A1, A2, B1, ... */
    int n = 0;
    while (n < VMU_MAX && (out[n] = maple_enum_type(n, MAPLE_FUNC_MEMCARD))) n++;
    return n;
}

/* Lee el primer archivo válido de cualquier VMU. Si ninguno lo es, deja choice y custom_fn como están. */
static void vmu_load(void) {
    ls_pack(choice, custom_fn, saved_blob);
    /* La VMU puede aparecer tras el primer escaneo de Maple: esperar hasta ~1,5 s solo si aún no hay ninguna. */
    for (int t = 0; t < 30 && !maple_enum_type(0, MAPLE_FUNC_MEMCARD); t++) thd_sleep(50);
    maple_device_t *v[VMU_MAX];
    int n = vmu_list(v), rejected = 0;
    char m[32];
    for (int i = 0; i < n; i++) {
        void *buf = NULL; int sz = 0;
        int r = vmufs_read(v[i], LS_FILENAME, &buf, &sz);
        int ok = r == 0 && ls_unpack((const unsigned char *)buf, sz, choice, custom_fn);
        if (r == 0 && !ok) rejected = 1;      /* existe pero no es válido: se ignora */
        if (buf) free(buf);
        if (ok) {
            vmu_pref = vmu_slot(v[i]);
            ls_pack(choice, custom_fn, saved_blob);
            snprintf(m, sizeof m, "LOADED FROM VMU %c%c", 'A' + v[i]->port, '0' + v[i]->unit);
            vmu_set(m, COL_OK);
            return;
        }
    }
    if (rejected) vmu_set("SAVE FILE REJECTED", 0xf800);
    else vmu_set(n ? "NO SAVED LAYOUTS" : "NO VMU: NOT SAVED", COL_G);
}

/* Prioridad al guardar: 0 = la ranura usada antes, 1 = otra VMU que ya tiene el archivo, 2 = el resto. */
static int vmu_rank(maple_device_t *d) {
    if (vmu_slot(d) == vmu_pref) return 0;
    void *buf = NULL; int sz = 0;
    int r = vmufs_read(d, LS_FILENAME, &buf, &sz);
    if (buf) free(buf);
    return r == 0 ? 1 : 2;
}

/* Escribe solo si algo cambió desde lo último leído/guardado. Prueba las VMU en orden de prioridad hasta que una
 * acepte; solo toca su propio archivo. Devuelve 0 si guardó o no había nada que guardar, -1 si no pudo. */
static int vmu_save(void) {
    unsigned char blob[LS_SIZE], file[LS_FILE_SIZE];
    char m[32];
    vmu_failed = 0;
    ls_pack(choice, custom_fn, blob);
    if (!memcmp(blob, saved_blob, LS_SIZE)) return 0;

    maple_device_t *v[VMU_MAX];
    int rank[VMU_MAX], n = vmu_list(v), err = 0, err_slot = 0;
    if (!n) { vmu_set("NO VMU: NOT SAVED", 0xf800); vmu_failed = 1; return -1; }
    for (int i = 0; i < n; i++) rank[i] = vmu_rank(v[i]);

    memset(file, 0, sizeof file);             /* vmufs_write lee un bloque entero: sin basura de la pila */
    memcpy(file, blob, LS_SIZE);
    for (int pass = 0; pass < 3; pass++)
        for (int i = 0; i < n; i++) {
            if (rank[i] != pass) continue;
            int rc = vmufs_write(v[i], LS_FILENAME, file, LS_FILE_SIZE, VMUFS_OVERWRITE);
            if (rc == 0) {
                vmu_pref = vmu_slot(v[i]);
                memcpy(saved_blob, blob, LS_SIZE);
                snprintf(m, sizeof m, "SAVED TO VMU %c%c", 'A' + v[i]->port, '0' + v[i]->unit);
                vmu_set(m, COL_OK);
                return 0;
            }
            if (rc != VMUFS_E_NOSPACE && !err) { err = rc; err_slot = vmu_slot(v[i]); }
        }
    /* -1 no se pudo leer la tarjeta, -3 no borra, -4 datos, -5 FAT, -6 directorio (la tarjeta puede quedar dañada) */
    if (err) snprintf(m, sizeof m, "VMU %c%c SAVE FAILED (%d)", 'A' + err_slot / 8, '0' + err_slot % 8, err);
    else snprintf(m, sizeof m, "VMU FULL: NOT SAVED");
    vmu_set(m, 0xf800);
    vmu_failed = 1;
    return -1;
}
