# Lo que no sale de las ROM (gdi-from-rom)

## Conversión del programa a Dreamcast (`dc_conversion.json`)
28 zonas / 1272 B (entrada Maple, acceso al GD-ROM, literales) escritas por **megavolt** (dreamcast-talk.com) para su port.
Se incluyen sin cambios y con crédito; los derechos son de megavolt y la licencia MIT del repositorio **no** las cubre (ver [NOTICE](../../NOTICE.md)).
`dc_conversion.py extract` permite volver a extraerlas de una copia del port.

## Driver propio (`gdrom_driver.S`, experimental)
Reemplaza tres de las zonas. Se escribió desde el contrato medido en el programa de Atomiswave y las syscalls de KOS, **no es clean-room**.

## Plantillas del disco (`templates/`)
No se distribuyen. `extract_templates.py` las toma del GDI de referencia (contienen código de arranque de Sega, `IP.BIN`).
`templates.json` guarda solo largos y SHA-256 de referencia. `gen_templates.py` genera un reemplazo experimental.
