/* KOF XI */
#pragma once
#define GAME_MENU_TITLE "KOF XI  BUTTON CONFIG"
#define GAME_SECTORS 582u               /* 1,189,920 B útiles -> 582 sectores de 2048 */
#define GAME_READ_SECTORS 640u          /* juego + 58 de relleno (ver main.c) */
#define GAME_HAS_MADGEAR 1
#define LAYER_COIN_ALWAYS 0             /* la tabla solo fuerza el bit de la moneda si algún botón es COIN */
/* bloque web_cfg (menu_draw.h, web/core.js): 8 caracteres y su suma */
#define WEB_CFG_MAGIC "KOFXICFG"
#define WEB_CFG_MAGIC_CHARS 'K','O','F','X','I','C','F','G'
#define WEB_CFG_MAGIC_SUM 593
/* archivo de la VMU (layout_store.h) */
#define LS_MAGIC "KFXL"
#define LS_VERSION 5
#define LS_FILENAME "KOFXILAYOUT"
