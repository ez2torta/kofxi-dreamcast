/* Ficha del juego para el que se compila el loader (GAME=kofxi|ngbc en el Makefile) y sus datos generados. */
#pragma once
#ifdef GAME_NGBC
#include "layer_data_ngbc.h"
#include "game_ngbc.h"
#else
#include "layer_data.h"
#include "game_kofxi.h"
#endif
