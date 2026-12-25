/* Dibujo y estado del menú (sin KOS: se previsualiza en el host con test_menu_preview.c).
 * Quien incluye define antes: gfx_rect(x, y, w, h, col) y gfx_text(x, y, s, fg, bg) con fuente fija 12x24. */
#pragma once
#include <stdio.h>
#include <string.h>
#include "game.h"
#include "layout_store.h"
#include "madgear_opt.h"
#if HAVE_MADGEAR
#define MG_HELP(line) line,
#else
#define MG_HELP(line)
#endif

#define CW 12                       /* ancho de glifo; alto 24 */
#define COL_BG  0x0000              /* RGB565 */
#define COL_BOX 0x2104
#define COL_W   0xffff
#define COL_Y   0xffe0
#define COL_G   0x8410
#define COL_DIM 0x4208
#define COL_OK  0x07ff

static unsigned char custom_fn[N_CUSTOM][LAYER_N_BTN];   /* sesión: sin guardar */
static int choice[2];
/* Bloque opcional que el builder web parchea en el binario del loader: layout inicial de P1/P2 y CUSTOM 1/2.
 * El valor por defecto es JAPAN/JAPAN y CUSTOM en STOCK; el menu de la consola y la VMU siguen funcionando igual. */
#define WEB_CFG_VERSION 2           /* 2: numeración de funciones con hotkeys y COIN; la 1 tenía NONE = 5 y STOCK = 6 */
#define WEB_CFG_OFF_CHOICE 9
#define WEB_CFG_OFF_CUSTOM 11
#define WEB_CFG_LEN (WEB_CFG_OFF_CUSTOM + N_CUSTOM * LAYER_N_BTN + 1)
static unsigned char web_cfg[WEB_CFG_LEN] = {
    WEB_CFG_MAGIC_CHARS, WEB_CFG_VERSION, 0, 0,
    LAYER_FN_DEFAULT, LAYER_FN_DEFAULT, LAYER_FN_DEFAULT, LAYER_FN_DEFAULT, LAYER_FN_DEFAULT, LAYER_FN_DEFAULT,
    LAYER_FN_DEFAULT, LAYER_FN_DEFAULT, LAYER_FN_DEFAULT, LAYER_FN_DEFAULT, LAYER_FN_DEFAULT, LAYER_FN_DEFAULT,
    (WEB_CFG_MAGIC_SUM + WEB_CFG_VERSION + N_CUSTOM * LAYER_N_BTN * LAYER_FN_DEFAULT) & 255   /* suma de los bytes 0..22; se recalcula al parchear */
};
#ifndef INTRO_TOGGLE
#define INTRO_TOGGLE 0          /* 1: el builder puso el toggle de la música de la intro (driver propio) */
#endif
static int intro_sel;                 /* 0 = ARCADE (sin cambios), 1 = ARRANGE (PS2 a 24 kHz); siempre 0 al arrancar y no se guarda */
static int madgear_on;                /* 1 = aplicar Mad Gear + rematch v11 + contador de daño del combo; siempre 0 al arrancar y no se guarda */
static unsigned cheat_mask;           /* bit i = cheat i activo; siempre 0 al arrancar y no se guarda */
static char vmu_status[32];          /* estado del guardado en la VMU (lo escribe main.c) */
static unsigned vmu_status_col = COL_G;

/* Disposición de un stick arcade: arriba X Y Z, abajo A B C (índices de layer_btn_names: A B X Y C Z). */
static const int grid[2][3] = {{2, 3, 5}, {0, 1, 4}};
/* Función nativa del port por botón (A=LK B=HK X=LP Y=HP C=E; Z sin función): para mostrar STOCK. */
static const int native_fn[LAYER_N_BTN] = {2, 3, 0, 1, 4, LAYER_FN_DEFAULT};

static const unsigned char *fn_of(int c) {
    return c < LAYER_N_LAYOUTS ? layer_preset_fn[c] : custom_fn[c - LAYER_N_LAYOUTS];
}
static void choice_name(int c, char *out, int n) {
    if (c < LAYER_N_LAYOUTS) snprintf(out, n, "%s", layer_names[c]);
    else snprintf(out, n, "CUSTOM %d", (c - LAYER_N_LAYOUTS + 1) % 10);
}
static int eff_fn(const unsigned char *fn, int b) { return fn[b] >= LAYER_FN_DEFAULT ? native_fn[b] : fn[b]; }
static int web_cfg_ok(void) {
    unsigned sum = 0;
    if (memcmp(web_cfg, WEB_CFG_MAGIC, 8) || web_cfg[8] != WEB_CFG_VERSION) return 0;
    for (int i = 0; i < WEB_CFG_LEN - 1; i++) sum += web_cfg[i];
    if ((unsigned char)sum != web_cfg[WEB_CFG_LEN - 1]) return 0;
    for (int p = 0; p < 2; p++) if (web_cfg[WEB_CFG_OFF_CHOICE + p] >= N_CHOICE) return 0;
    for (int i = 0; i < N_CUSTOM * LAYER_N_BTN; i++)
        if (web_cfg[WEB_CFG_OFF_CUSTOM + i] > LAYER_FN_DEFAULT) return 0;
    return 1;
}
static void init_custom(void) {
    for (int i = 0; i < N_CUSTOM; i++) memset(custom_fn[i], LAYER_FN_DEFAULT, LAYER_N_BTN);
    choice[0] = choice[1] = 0;
    if (web_cfg_ok()) {
        for (int p = 0; p < N_CUSTOM; p++) {
            choice[p] = web_cfg[WEB_CFG_OFF_CHOICE + p];
            memcpy(custom_fn[p], web_cfg + WEB_CFG_OFF_CUSTOM + p * LAYER_N_BTN, LAYER_N_BTN);
        }
    }
}

/* ---- geometría ---------------------------------------------------------- */
#define BOX_W 300
#define BOX_H 190
#define BOX_Y 48
#define BOX_X(p) (16 + (p) * (BOX_W + 8))
#define CELL_W 88
#define CELL_H 62
#define CELL_GAP 8
#define COVER_X 16
#define COVER_Y 246
#define COVER_SIZE 224
#define PANEL_X 264
#define PANEL_Y 256

static void gfx_frame(int x, int y, int w, int h, int t, unsigned col) {
    gfx_rect(x, y, w, t, col); gfx_rect(x, y + h - t, w, t, col);
    gfx_rect(x, y, t, h, col); gfx_rect(x + w - t, y, t, h, col);
}
static void text_center(int x, int y, int w, const char *s, unsigned fg, unsigned bg) {
    gfx_text(x + (w - (int)strlen(s) * CW) / 2, y, s, fg, bg);
}

/* Una cajita de jugador. cursor = índice de botón resaltado en el editor, o -1. */
static void draw_box(int p, int focused, int cursor) {
    int bx = BOX_X(p), by = BOX_Y;
    char l[40], nm[16];
    gfx_rect(bx, by, BOX_W, BOX_H, COL_BOX);
    gfx_frame(bx, by, BOX_W, BOX_H, 2, focused ? COL_Y : COL_DIM);
    choice_name(choice[p], nm, sizeof nm);
    snprintf(l, sizeof l, focused ? "P%d  < %-9s >" : "P%d    %-9s  ", p + 1, nm);
    gfx_text(bx + 12, by + 8, l, focused ? COL_Y : COL_W, COL_BOX);
    const unsigned char *fn = fn_of(choice[p]);
    for (int r = 0; r < 2; r++)
        for (int c = 0; c < 3; c++) {
            int b = grid[r][c];
            int cx = bx + 10 + c * (CELL_W + CELL_GAP), cy = by + 44 + r * (CELL_H + CELL_GAP);
            int cur = cursor == b;
            gfx_rect(cx, cy, CELL_W, CELL_H, cur ? 0x4a69 : COL_BG);
            gfx_frame(cx, cy, CELL_W, CELL_H, cur ? 2 : 1, cur ? COL_Y : COL_DIM);
            gfx_text(cx + 6, cy + 4, layer_btn_names[b], COL_G, cur ? 0x4a69 : COL_BG);
            const char *f = layer_fn_names[eff_fn(fn, b)];
            text_center(cx, cy + 32, CELL_W, f, fn[b] == LAYER_FN_COIN ? COL_Y : fn[b] >= LAYER_FN_DEFAULT && choice[p] >= LAYER_N_LAYOUTS ? COL_G : COL_W,
                        cur ? 0x4a69 : COL_BG);
        }
}

static void draw_title(const char *s) {
    char l[48];
    snprintf(l, sizeof l, "%-24s", s);
    gfx_text(16, 12, l, COL_Y, COL_BG);
    gfx_text(372, 12, "by Tortita (ez2torta)", COL_G, COL_BG);     /* 21 glifos: x 372..624 */
}
static void draw_panel(const char *const *lines, int n) {
    gfx_rect(PANEL_X, PANEL_Y, 640 - PANEL_X, 480 - PANEL_Y, COL_BG);
    for (int i = 0; i < n; i++) gfx_text(PANEL_X, PANEL_Y + 6 + i * (n > 6 ? 24 : n > 5 ? 26 : 32), lines[i], i == n - 1 ? COL_Y : COL_G, COL_BG);
    char st[32];
    snprintf(st, sizeof st, "%-26s", vmu_status);
    gfx_text(PANEL_X, n > 6 ? 432 : 424, st, vmu_status_col, COL_BG);       /* con 7 líneas el estado y el crédito bajan 8 y 4 px */
    gfx_text(PANEL_X, n > 6 ? 456 : 452, "github.com/ez2torta", COL_DIM, COL_BG);
}

#if LAYER_N_CHEATS
#define CHEATS_HELP(line) line,
static int cheats_on(void) {
    int n = 0;
    for (int i = 0; i < LAYER_N_CHEATS; i++) n += cheat_mask >> i & 1;
    return n;
}
#else
#define CHEATS_HELP(line)
#endif
static void draw_main(int focus) {
#if LAYER_N_CHEATS
    char cl[32];
    snprintf(cl, sizeof cl, "Y: CHEATS (%d ON)", cheats_on());
#endif
#if HAVE_MADGEAR
    char ml[32];
    snprintf(ml, sizeof ml, "X: MAD GEAR (%s)", madgear_on ? "ON" : "OFF");
#endif
#if INTRO_TOGGLE
    static const char *const intro_names[] = {"ARCADE", "ARRANGE"};
    char il[32];
    snprintf(il, sizeof il, "B: MUSIC (%s)", intro_names[intro_sel]);
    const char *const help[] = {"LEFT/RIGHT: PLAYER", "UP/DOWN: LAYOUT", "A: EDIT CUSTOM", CHEATS_HELP(cl) MG_HELP(ml) il, "START: BOOT GAME"};
    const int nhelp = (int)(sizeof help / sizeof help[0]);
#else
    const char *const help[] = {"LEFT/RIGHT: PLAYER", "UP/DOWN: LAYOUT", "A: EDIT CUSTOM", CHEATS_HELP(cl) MG_HELP(ml) "START: BOOT GAME"};
    const int nhelp = (int)(sizeof help / sizeof help[0]);
#endif
    draw_title(GAME_MENU_TITLE);
    draw_box(0, focus == 0, -1);
    draw_box(1, focus == 1, -1);
    draw_panel(help, nhelp);
}
static void draw_editor(int port, int cursor_btn) {
    static const char *const help[] = {"D-PAD: BUTTON", "A: NEXT FUNCTION", "X: PREVIOUS", "Y: RESET (STOCK)", "L = Z   R = C", "B: BACK"};
    char t[48];
    snprintf(t, sizeof t, "EDIT CUSTOM %d  (P%d)", (choice[port] - LAYER_N_LAYOUTS + 1) % 10, port + 1);
    draw_title(t);
    draw_box(port, 1, cursor_btn);
    draw_box(port ^ 1, 0, -1);
    draw_panel(help, 6);
}

#if LAYER_N_CHEATS
/* Pantalla de cheats: una fila por cheat; cursor = fila resaltada. */
static void draw_cheats(int cursor) {
    char l[64];
    draw_title("CHEATS");
    gfx_rect(0, 44, 640, 480 - 44, COL_BG);
    for (int i = 0; i < LAYER_N_CHEATS; i++) {
        int y = 52 + i * 30, on = cheat_mask >> i & 1;
        gfx_rect(16, y - 2, 608, 28, i == cursor ? 0x4a69 : COL_BG);
        snprintf(l, sizeof l, "%c %-3s %-12s %-24s", i == cursor ? '>' : ' ', on ? "ON" : "OFF", layer_cheat_names[i], layer_cheat_desc[i]);
        gfx_text(24, y, l, on ? COL_OK : (i == cursor ? COL_W : COL_G), i == cursor ? 0x4a69 : COL_BG);
    }
    gfx_text(24, 366, "EXPERIMENTAL: ONLY TESTED ON A HOST", COL_Y, COL_BG);
    gfx_text(24, 390, "OFF AT EVERY BOOT. NOT SAVED.", COL_G, COL_BG);
    gfx_text(24, 418, "UP/DOWN: MOVE   A: ON/OFF", COL_W, COL_BG);
    gfx_text(24, 444, "B: BACK         START: BOOT", COL_W, COL_BG);
    gfx_text(PANEL_X + 100, 452, "github.com/ez2torta", COL_DIM, COL_BG);
}
#endif
