/* Loader mínimo de button config para el GDI Dreamcast de KOF XI.
 *
 * Patrón de senkosp2dreamcast (loader/main.c + kit/loader/handoff.S): KOS enlaza este
 * programa en 0x8C010000, la misma dirección donde va el juego. Por eso el juego se lee
 * a RAM alta (STAGING) y solo handoff.S, relocado y sin caché, lo copia a su destino.
 *
 * Aquí no hay tablas de parches ni shim: el juego ya es de Dreamcast. Se parchea la copia en
 * RAM alta (gancho + stub + tablas de dreamcast/button-layer/layer.py) y el disco no cambia.
 * Con menú el parche va siempre: lleva el reset START+A+B+X+Y (1 s -> menú de la consola). Con LOADER_MENU=0 no se toca ni un byte. */
#include <kos.h>
#include <string.h>
#include "layer_data.h"
#include "apply_layer.h"
#include "layout_store.h"
#include "vmu_logo.h"

#ifndef LOADER_MENU
#define LOADER_MENU 1           /* 0: sin menú, todo PORT (comprobación B3) */
#endif
#ifndef LOADER_STAGE
#define LOADER_STAGE 0          /* diagnóstico: 1 = para tras iniciar KOS, 2 = tras leer el juego del GD, 3 = tras parchear; 0 = completo */
#endif
#ifndef GAME_READ_SECTORS
#define GAME_READ_SECTORS 640u  /* se leen 640 sectores: el juego (582) + 58 de relleno. Leer los últimos sectores del track
                                   devuelve basura en la consola real (GDEMU) sin dar error; make_gdi.py añade 64 de ceros */
#endif
#ifndef GAME_LBA
#define GAME_LBA 450256u        /* LBA del .gdi: track04 = loader (256 sectores) + juego; ver make_gdi.py */
#endif
#define GAME_FAD (GAME_LBA + 150u)   /* KOS lee por FAD = LBA del GDI + 150 */
#ifndef GAME_SECTORS
#define GAME_SECTORS 582u       /* 1,189,920 B útiles -> 582 sectores de 2048 */
#endif
#define GAME_ENTRY 0x8c010000u  /* entrada = base de carga (verificar en B3, ver README) */

/* RAM alta: bajo la pila de KOS (0x8d000000), sobre el loader y su heap. */
#define STAGING_ADDR    0x8c800000u
#define STAGE_RECORDS   0x8ca00000u
#define HANDOFF_SCRATCH 0x8ca01000u
#define P2ADDR(a) ((uint32)(a) | 0xa0000000u)

extern void handoff(uint32 records_p2, uint32 entry);
extern uint8 handoff_end[];

struct rec { uint32 src, dst, len; };

static uint32 held;
static uint32 buttons(int nth) {
    maple_device_t *c = maple_enum_type(nth, MAPLE_FUNC_CONTROLLER);
    cont_state_t *st = c ? (cont_state_t *)maple_dev_status(c) : NULL;
    return st ? (uint32)st->buttons : 0;
}
static uint32 edge(void) {          /* un sondeo ~60 Hz; devuelve pulsaciones nuevas */
    uint32 cur = buttons(0);
    static int combo;               /* START+A+B+X+Y ~1 s: menú de la consola, igual que dentro del juego */
    combo = (cur & CONT_RESET_BUTTONS) == CONT_RESET_BUTTONS ? combo + 1 : 0;
    if (combo >= 60) arch_menu();
    uint32 e = combo ? 0 : cur & ~held;     /* con la combinación puesta, START no arranca el juego */
    held = cur;
    thd_sleep(16);
    return e;
}

/* ---- primitivas gráficas (el dibujo del menú está en menu_draw.h) ------- */
static void gfx_rect(int x, int y, int w, int h, unsigned col) {
    for (int j = 0; j < h; j++) {
        uint16 *d = vram_s + (y + j) * 640 + x;
        for (int i = 0; i < w; i++) d[i] = (uint16)col;
    }
}
static void gfx_text(int x, int y, const char *s, unsigned fg, unsigned bg) {
    bfont_draw_str_ex(vram_s + y * 640 + x, 640, fg, bg, 16, true, s);
}
static void text(int x, int y, const char *s) { gfx_text(x, y, s, 0xffff, 0); }
static void say(const char *s) { text(24, 440, "                                        "); text(24, 440, s); }

#include "menu_draw.h"
#include "vmu_io.h"          /* carga y guardado en la VMU */

extern uint8 cover_bin[];
extern uint8 cover_bin_end[];
static void draw_cover(void) {          /* 224x224 RGB565 LE directo; sin archivo = nada */
    if ((uint32)(cover_bin_end - cover_bin) != COVER_SIZE * COVER_SIZE * 2) return;
    for (int y = 0; y < COVER_SIZE; y++)   /* memcpy: el blob no garantiza alineación de uint16 */
        memcpy(vram_s + (COVER_Y + y) * 640 + COVER_X, cover_bin + y * COVER_SIZE * 2, COVER_SIZE * 2);
}

/* ---- logo en la pantalla de todas las VMU: se queda puesto durante el juego --- */
static void vmu_logo_show(void) {
    maple_device_t *d;
    for (int i = 0; i < VMU_MAX && (d = maple_enum_type(i, MAPLE_FUNC_LCD)); i++) vmu_draw_lcd(d, vmu_logo);
}

/* ---- editor de un slot CUSTOM: cursor sobre la cuadrícula X Y Z / A B C --- */
static void editor(int port) {
    int slot = choice[port] - LAYER_N_LAYOUTS, r = 0, c = 0;
    draw_editor(port, grid[r][c]);
    for (;;) {
        uint32 e = edge();
        if (e & CONT_B) { vmu_save(); return; }
        if (e & CONT_DPAD_UP)    r = 0;
        if (e & CONT_DPAD_DOWN)  r = 1;
        if (e & CONT_DPAD_LEFT)  c = (c + 2) % 3;
        if (e & CONT_DPAD_RIGHT) c = (c + 1) % 3;
        int b = grid[r][c];
        if (e & CONT_Y) memset(custom_fn[slot], LAYER_FN_DEFAULT, LAYER_N_BTN);
        if (e & (CONT_A | CONT_X))      /* A siguiente, X anterior: LP HP LK HK E, hotkeys, COIN, NONE, STOCK */
            custom_fn[slot][b] = (unsigned char)((custom_fn[slot][b] + ((e & CONT_A) ? 1 : LAYER_N_FN - 1)) % LAYER_N_FN);
        if (e) draw_editor(port, grid[r][c]);
    }
}

/* ---- cheats: A conmuta, B vuelve (START sale al arranque del juego) ----- */
static int cheats_screen(void) {          /* 1 = START (arrancar) */
    int cur = 0;
    for (int i = 0; i < 640 * 480; i++) vram_s[i] = 0;
    draw_cheats(cur);
    for (;;) {
        uint32 e = edge();
        if (e & CONT_START) return 1;
        if (e & CONT_B) return 0;
        if (e & CONT_DPAD_UP)   cur = (cur + LAYER_N_CHEATS - 1) % LAYER_N_CHEATS;
        if (e & CONT_DPAD_DOWN) cur = (cur + 1) % LAYER_N_CHEATS;
        if (e & CONT_A) cheat_mask ^= 1u << cur;
        if (e) draw_cheats(cur);
    }
}

/* ---- pantalla principal: las dos cajitas a la vez ----------------------- */
static void menu_run(void) {
    int focus = 0;
    for (int i = 0; i < 640 * 480; i++) vram_s[i] = 0;
    draw_cover();
    draw_main(focus);
    for (;;) {
        uint32 e = edge();
        if (e & CONT_START) { vmu_save(); return; }
        if (e & CONT_Y) {
            int boot = cheats_screen();
            if (boot) { vmu_save(); return; }
            for (int i = 0; i < 640 * 480; i++) vram_s[i] = 0;
            draw_cover();
            e = 1;
        }
#if HAVE_MADGEAR
        if (e & CONT_X) madgear_on ^= 1;
#endif
#if INTRO_TOGGLE
        if (e & CONT_B) intro_sel = (intro_sel + 1) % 2;
#endif
        if (e & (CONT_DPAD_LEFT | CONT_DPAD_RIGHT)) focus ^= 1;
        if (e & CONT_DPAD_UP)   choice[focus] = (choice[focus] + N_CHOICE - 1) % N_CHOICE;
        if (e & CONT_DPAD_DOWN) choice[focus] = (choice[focus] + 1) % N_CHOICE;
        if ((e & CONT_A) && choice[focus] >= LAYER_N_LAYOUTS) editor(focus);
        if (e) draw_main(focus);
    }
}

static void halt(const char *msg) {
    for (int i = 0; i < 640 * 480; i++) vram_s[i] = 0xf800;
    text(24, 24, msg);
    for (;;) thd_sleep(1000);
}

int main(int argc, char **argv) {
    (void)argc; (void)argv;
    vid_set_mode(DM_640x480, PM_RGB565);
    bfont_set_encoding(BFONT_CODE_ISO8859_1);
    maple_wait_scan();
    init_custom();
#if LOADER_STAGE == 1
    for (int i = 0; i < 640 * 480; i++) vram_s[i] = 0x001f;
    text(24, 24, "STAGE 1: KOS OK");
    for (;;) thd_sleep(1000);
#endif
#if LOADER_MENU
    vmu_load();                             /* espera a que aparezca la VMU */
    vmu_logo_show();
    menu_run();
#endif
    for (int i = 0; i < 640 * 480; i++) vram_s[i] = 0;
    say("LOADING...");
    if (vmu_failed) {                       /* START guarda y sale del menú: dar tiempo a leer el fallo */
        gfx_text(24, 408, vmu_status, 0xf800, 0);
        thd_sleep(2500);
    }

    vmu_logo_show();                        /* otra vez: VMU conectada con el menú abierto */
    cdrom_reinit();
    uint8 *buf = (uint8 *)STAGING_ADDR;
    for (uint32 done = 0; done < GAME_READ_SECTORS; done += 64) {
        uint32 n = GAME_READ_SECTORS - done > 64 ? 64 : GAME_READ_SECTORS - done;
        if (cdrom_read_sectors(buf + done * 2048, GAME_FAD + done, n) != ERR_OK)
            halt("GD READ FAIL");
    }
    /* Los primeros 16 B del juego no los toca ninguna capa: si no coinciden, la lectura es mala. */
    static const unsigned char game_head[16] = {0x02,0xd2,0x02,0x93,0x32,0x22,0x03,0xa0,0x09,0x00,0xff,0x00,0x1c,0x81,0x5f,0xa0};
    if (memcmp(buf, game_head, sizeof game_head)) {
        char m[48];
        snprintf(m, sizeof m, "BAD GAME READ @FAD %u", (unsigned)GAME_FAD);
        for (int i = 0; i < 640 * 480; i++) vram_s[i] = 0xf800;
        text(24, 24, m);
        for (int r = 0; r < 2; r++) {
            snprintf(m, sizeof m, "%02x%02x%02x%02x %02x%02x%02x%02x", buf[r*8], buf[r*8+1], buf[r*8+2], buf[r*8+3],
                     buf[r*8+4], buf[r*8+5], buf[r*8+6], buf[r*8+7]);
            text(24, 72 + r * 30, m);
        }
        for (;;) thd_sleep(1000);
    }
#if LOADER_STAGE == 2
    for (int i = 0; i < 640 * 480; i++) vram_s[i] = 0x07e0;
    text(24, 24, "STAGE 2: GD READ OK");
    for (;;) thd_sleep(1000);
#endif
    unsigned char tables[2][LAYER_TABLE_SIZE];
    for (int p = 0; p < 2; p++) {
        if (choice[p] < LAYER_N_LAYOUTS) memcpy(tables[p], layer_tables[choice[p]], LAYER_TABLE_SIZE);
        else layer_build_table(custom_fn[choice[p] - LAYER_N_LAYOUTS], tables[p]);
    }
#if !LOADER_MENU
    (void)tables;                       /* sin menú no se aplica la capa: ni un byte cambia respecto al juego original */
    cheat_mask = 0;
    madgear_on = 0;
    intro_sel = 0;
#endif
    /* El parche se escribe por el alias sin caché (P2) tras vaciar la caché: en la consola real las líneas con el
       gancho no llegaban a la RAM cuando se escribían por P1 (el stub y las tablas sí). Ver el informe del 2026-11-23. */
    dcache_purge_all();
    if (madgear_on && apply_madgear((uint8 *)P2ADDR(buf)) < 0) {
        say("NOT THE ORIGINAL GAME: NO MAD GEAR");
        thd_sleep(2000);
    }
#if INTRO_TOGGLE
    if (intro_sel && apply_intro((uint8 *)P2ADDR(buf), intro_sel) < 0) {
        say("NO MUSIC TOGGLE IN THIS GAME");
        thd_sleep(2000);
    }
#endif
#if LOADER_MENU
    if (apply_layer((uint8 *)P2ADDR(buf), tables, cheat_mask) < 0) {
        say("UNEXPECTED GAME BYTES: NO REMAP/CHEATS");
        thd_sleep(2000);
    }
#endif

    struct rec *rec = (struct rec *)STAGE_RECORDS;
    rec[0].src = P2ADDR(buf); rec[0].dst = P2ADDR(LAYER_LOAD_BASE); rec[0].len = LAYER_PAYLOAD_LEN;
    rec[1].src = 0; rec[1].dst = 0; rec[1].len = 0;

    uint32 ho_len = (uint32)((uint8 *)handoff_end - (uint8 *)handoff);
    memcpy((void *)HANDOFF_SCRATCH, (void *)handoff, ho_len);
    dcache_purge_range(STAGING_ADDR, LAYER_PAYLOAD_LEN);
    dcache_purge_range(STAGE_RECORDS, sizeof(struct rec) * 2);
    dcache_purge_range(HANDOFF_SCRATCH, ho_len);

#if LOADER_STAGE == 3
    for (int i = 0; i < 640 * 480; i++) vram_s[i] = 0x07e0;
    text(24, 24, "STAGE 3: PATCH OK");
    for (;;) thd_sleep(1000);
#endif
    irq_disable();
    *(volatile uint32 *)0xff000010 = 0;            /* MMUCR: MMU apagada */
    *(volatile uint32 *)0xa05f8008 = 3;            /* TA/PVR a estado de BIOS */
    (void)*(volatile uint32 *)0xa05f8008;
    *(volatile uint32 *)0xa05f8008 = 0;
    *(volatile uint32 *)0xa05f6900 = 0xffffffff;
    *(volatile uint32 *)0xa05f690c = 0xffffffff;

    void (*ho)(uint32, uint32) = (void *)P2ADDR(HANDOFF_SCRATCH);
    ho(P2ADDR(STAGE_RECORDS), GAME_ENTRY);
    halt("HANDOFF RETURNED");
    return 0;
}
