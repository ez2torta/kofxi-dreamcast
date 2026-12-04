# Código de terceros: handoff.S (naomi-dc-port-kit / senkosp2dreamcast)

- **Archivo:** `loader/handoff.S` (58 líneas, ensamblador SH-4, sin modificar).
- **Origen:** https://github.com/CaptainKoffski/senkosp2dreamcast, ruta `kit/loader/handoff.S` («naomi-dc-port-kit»),
  commit `098b8ef` del repositorio (último que toca ese archivo: ``).
- **Autor y licencia:** © 2026 CaptainKoffski, licencia MIT (ver `LICENSE` en esta carpeta; se conserva el aviso original).
- **SHA-256 del archivo:** `b2cacfd55f8f46243efb9b61d482c8b9b6b13884f8e7b14763f856ff11b584d8`
- **Para qué lo usamos:** copia los registros `{origen, destino, largo}` a RAM y salta al juego desde una zona sin caché; es el último paso del
  loader de `dreamcast/loader/` (ver `dreamcast/loader/README.md`). El patrón del loader completo (KOS arranca, se lee el juego a RAM alta,
  traspaso) sigue el de senkosp2dreamcast.
- **Cambios locales:** ninguno. Para actualizarlo, volver a copiar el archivo desde el origen y registrar aquí el commit y el SHA-256.
- **Más del mismo origen:** el kit trae además herramientas para masterizar el GDI (`kit/scripts/make_gdi.py`) y otros componentes; no se copian aquí.
