/* Vista previa en el host: ejecuta el dibujo real de menu_draw.h y emite las llamadas gráficas
 * (una por línea) para que preview_menu.py las renderice y compruebe los límites. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static void gfx_rect(int x, int y, int w, int h, unsigned col) { printf("R %d %d %d %d %u\n", x, y, w, h, col); }
static void gfx_text(int x, int y, const char *s, unsigned fg, unsigned bg) { printf("T %d %d %u %u %s\n", x, y, fg, bg, s); }
#include "menu_draw.h"
int main(int argc, char **argv) {
    init_custom();
    snprintf(vmu_status, sizeof vmu_status, "LAYOUTS LOADED FROM VMU"); vmu_status_col = COL_OK;
    const char *mode = argc > 1 ? argv[1] : "main";
    if (!strcmp(mode, "main")) { choice[0] = 0; choice[1] = 1; draw_main(0); }
    else if (!strcmp(mode, "main2")) { choice[0] = 2; choice[1] = 3; draw_main(1); }
    else if (!strcmp(mode, "main4")) { choice[0] = LAYER_N_LAYOUTS - 2; choice[1] = LAYER_N_LAYOUTS - 1; draw_main(1); }
#if LAYER_N_CHEATS
    else if (!strcmp(mode, "cheats")) { cheat_mask = 0x2a5; draw_cheats(9); }
#endif
    else if (!strcmp(mode, "main3")) { cheat_mask = 0x15; choice[0] = 0; choice[1] = 1; draw_main(0); }
    else if (!strcmp(mode, "edit")) {
        choice[0] = 0; choice[1] = LAYER_N_LAYOUTS;            /* P2 en CUSTOM 1 */
        const unsigned char ex[] = {5, 6, 7, 8, LAYER_FN_COIN, 4}; memcpy(custom_fn[0], ex, 6);   /* las 4 hotkeys, C = COIN, Z = E */
        draw_editor(1, grid[0][2]);
    }
    return 0;
}
