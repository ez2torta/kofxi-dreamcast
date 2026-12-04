/* Mad Gear es opcional: se compila solo si existe madgear_data.h (no se distribuye con este repositorio). */
#pragma once
#if __has_include("madgear_data.h")
#define HAVE_MADGEAR 1
#else
#define HAVE_MADGEAR 0
#endif
