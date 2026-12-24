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
    else if (!strcmp(mode, "main2")) { choice[0] = 1; choice[1] = 0; custom_fn[0][0] = 0; custom_fn[0][4] = 5; draw_main(1); }
    else if (!strcmp(mode, "main4")) { choice[0] = 1; choice[1] = 1; draw_main(1); }
    else if (!strcmp(mode, "cheats")) { cheat_mask = 0x2a5; draw_cheats(9); }
    else if (!strcmp(mode, "main3")) { cheat_mask = 0x15; choice[0] = 0; choice[1] = 1; draw_main(0); }
    else if (!strcmp(mode, "edit")) {
        choice[0] = 0; choice[1] = 1;                          /* P2 en CUSTOM 2 */
        const unsigned char ex[] = {5, 6, 7, 8, 9, 4}; memcpy(custom_fn[1], ex, 6);   /* las 4 hotkeys, C = COIN, Z = E */
        draw_editor(1, grid[0][2]);
    }
    return 0;
}
