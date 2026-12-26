/* NeoGeo Battle Coliseum */
#pragma once
#define GAME_MENU_TITLE "NGBC  BUTTON CONFIG"
#define GAME_SECTORS 682u               /* 1,395,200 B útiles -> 682 sectores de 2048 */
#define GAME_READ_SECTORS 740u          /* juego + 58 de relleno (ver main.c) */
#define GAME_HAS_MADGEAR 0
#define LAYER_COIN_ALWAYS 1             /* la rutina de moneda mira siempre ese bit: la tabla lo fuerza a suelto también en STOCK */
#define WEB_CFG_MAGIC "NGBC_CFG"
#define WEB_CFG_MAGIC_CHARS 'N','G','B','C','_','C','F','G'
#define WEB_CFG_MAGIC_SUM 585
#define LS_MAGIC "NGBL"
#define LS_VERSION 2                    /* la 1 es la de ngbc-dreamcast (solo slots CUSTOM); se convierte al leer */
#define LS_FILENAME "NGBCLAYOUT"
#define LS_V1_CUSTOM_ONLY 1
