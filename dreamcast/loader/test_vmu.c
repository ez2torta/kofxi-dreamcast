/* Pruebas en el host de vmu_io.h con VMU simuladas. Sale con 0 si todo pasa.
 *   gcc -Wall -o /tmp/tv dreamcast/loader/test_vmu.c && /tmp/tv
 * Simula los códigos de vmufs de KOS (-1 tarjeta ilegible, -2 sin archivo, -7 sin espacio); no prueba Maple real. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct { int port, unit; } maple_device_t;
#define MAPLE_FUNC_MEMCARD 1
#define VMUFS_OVERWRITE 1

struct card { int in, full, dead, has; unsigned char data[512]; int writes; };
static struct card cards[4][3];               /* [puerto][ranura 1..2] */
static maple_device_t devs[4][3];

static maple_device_t *maple_enum_type(int n, int func) {
    (void)func;
    for (int p = 0; p < 4; p++)
        for (int u = 1; u <= 2; u++)
            if (cards[p][u].in && !n--) { devs[p][u] = (maple_device_t){p, u}; return &devs[p][u]; }
    return NULL;
}
static void thd_sleep(int ms) { (void)ms; }
static int vmufs_read(maple_device_t *d, const char *fn, void **out, int *sz) {
    struct card *c = &cards[d->port][d->unit];
    (void)fn; *out = NULL; *sz = 0;
    if (!c->in || c->dead) return -1;
    if (!c->has) return -2;
    *out = malloc(512); memcpy(*out, c->data, 512); *sz = 512;
    return 0;
}
static int vmufs_write(maple_device_t *d, const char *fn, void *in, int n, int flags) {
    struct card *c = &cards[d->port][d->unit];
    (void)fn; (void)flags;
    if (!c->in || c->dead) return -1;
    if (c->full && !c->has) return -7;        /* sobrescribir el propio archivo no necesita bloques nuevos */
    memcpy(c->data, in, n); c->has = 1; c->writes++;
    return 0;
}

static void gfx_rect(int x, int y, int w, int h, unsigned col) { (void)x; (void)y; (void)w; (void)h; (void)col; }
static void gfx_text(int x, int y, const char *s, unsigned fg, unsigned bg) { (void)x; (void)y; (void)s; (void)fg; (void)bg; }
#include "vmu_io.h"

static int fails;
#define CHECK(c, what) do { if (!(c)) { printf("FALLA: %s (estado: \"%s\")\n", what, vmu_status); fails++; } } while (0)
#define IS(s) (!strcmp(vmu_status, s))

static void reset(void) {                     /* arranque en frío: sin tarjetas y valores por defecto */
    memset(cards, 0, sizeof cards);
    vmu_pref = -1; vmu_failed = 0; vmu_status[0] = 0; choice[0] = choice[1] = 0;
    init_custom();
}
static void put_file(int p, int u, int c0) {  /* archivo válido con choice[0] = c0 */
    int ch[2] = {c0, 0};
    cards[p][u].in = cards[p][u].has = 1;
    ls_pack(ch, custom_fn, cards[p][u].data);
}
static int total_writes(void) {
    int n = 0;
    for (int p = 0; p < 4; p++) for (int u = 1; u <= 2; u++) n += cards[p][u].writes;
    return n;
}

int main(void) {
    /* stick sin ranuras y ninguna otra VMU */
    reset(); vmu_load();
    CHECK(IS("NO VMU: NOT SAVED"), "sin VMU al abrir");
    CHECK(vmu_save() == 0 && !vmu_failed, "sin cambios no se intenta guardar ni se da error");
    choice[0] = 1;
    CHECK(vmu_save() == -1 && vmu_failed && IS("NO VMU: NOT SAVED"), "con cambios y sin VMU");

    /* solo A2 */
    reset(); cards[0][2].in = 1; vmu_load();
    CHECK(IS("NO SAVED LAYOUTS"), "A2 sola, sin archivo");
    CHECK(vmu_save() == 0 && !total_writes(), "sin cambios no se crea archivo");
    choice[0] = 1;
    CHECK(vmu_save() == 0 && cards[0][2].writes == 1 && IS("SAVED TO VMU A2"), "guarda en A2");
    CHECK(vmu_save() == 0 && cards[0][2].writes == 1, "sin cambios nuevos no reescribe");
    reset(); put_file(0, 2, 1); vmu_load();
    CHECK(choice[0] == 1 && IS("LOADED FROM VMU A2"), "carga desde A2");

    /* la VMU pasa de A1 a A2 con el menú abierto (antes: -1) */
    reset(); put_file(0, 1, 1); vmu_load();
    cards[0][2] = cards[0][1]; memset(&cards[0][1], 0, sizeof cards[0][1]);
    choice[0] = 2;
    CHECK(vmu_save() == 0 && cards[0][2].writes == 1 && IS("SAVED TO VMU A2"), "movida de A1 a A2");

    /* se retira la única VMU con el menú abierto (cambio a stick) */
    reset(); put_file(0, 1, 1); vmu_load(); cards[0][1].in = 0; choice[0] = 2;
    CHECK(vmu_save() == -1 && IS("NO VMU: NOT SAVED"), "VMU retirada");
    cards[0][1].in = 1;
    CHECK(vmu_save() == 0 && !vmu_failed && IS("SAVED TO VMU A1"), "se reinserta y el reintento guarda");

    /* VMU conectada tarde con archivo: salir sin cambios no lo pisa */
    reset(); vmu_load(); put_file(0, 1, 3);
    CHECK(vmu_save() == 0 && !total_writes(), "no pisa con los valores por defecto");

    /* A1 llena, A2 libre */
    reset(); cards[0][1] = (struct card){.in = 1, .full = 1}; cards[0][2].in = 1; vmu_load(); choice[0] = 1;
    CHECK(vmu_save() == 0 && IS("SAVED TO VMU A2") && !cards[0][1].has, "salta la VMU llena");
    /* todas llenas */
    reset(); cards[0][1] = (struct card){.in = 1, .full = 1}; cards[1][1] = cards[0][1]; vmu_load(); choice[0] = 1;
    CHECK(vmu_save() == -1 && IS("VMU FULL: NOT SAVED"), "todas llenas");
    /* llena pero con el archivo: se sobrescribe */
    reset(); put_file(0, 1, 1); cards[0][1].full = 1; vmu_load(); choice[0] = 2;
    CHECK(vmu_save() == 0 && cards[0][1].writes == 1, "llena con archivo propio");

    /* se prefiere la VMU que ya tiene el archivo aunque no sea la primera */
    reset(); cards[0][1].in = 1; put_file(1, 1, 1); vmu_load(); choice[0] = 2;
    CHECK(vmu_save() == 0 && IS("SAVED TO VMU B1") && !cards[0][1].has, "vuelve a la VMU de origen");
    reset(); vmu_load(); cards[0][1].in = 1; put_file(0, 2, 3); choice[0] = 2;
    CHECK(vmu_save() == 0 && IS("SAVED TO VMU A2") && !cards[0][1].has, "archivo existente antes que tarjeta vacía");

    /* tarjeta ilegible */
    reset(); cards[0][1] = (struct card){.in = 1, .dead = 1}; vmu_load(); choice[0] = 1;
    CHECK(vmu_save() == -1 && IS("VMU A1 SAVE FAILED (-1)"), "ilegible: dice la ranura");
    cards[0][2].in = 1;
    CHECK(vmu_save() == 0 && IS("SAVED TO VMU A2"), "ilegible en A1, guarda en A2");

    /* archivo corrupto */
    reset(); put_file(0, 1, 1); cards[0][1].data[7] ^= 1; vmu_load();
    CHECK(IS("SAVE FILE REJECTED") && choice[0] == 0, "corrupto se ignora");
    CHECK(vmu_save() == 0 && !total_writes(), "sin cambios no se toca");

    if (fails) printf("%d fallas\n", fails); else printf("OK: carga y guardado en VMU simuladas\n");
    return fails != 0;
}
