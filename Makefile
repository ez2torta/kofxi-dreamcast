# KOF XI y NGBC, Atomiswave -> GDI de Dreamcast. Ver README.md. El juego se elige con GAME=kofxi (por defecto) o GAME=ngbc.
GAME ?= kofxi
PYTHON ?= python3
ROM_DIR ?= roms
DC_OUT ?= build/gdi-$(GAME)
DC_VOLUME ?= $(if $(filter ngbc,$(GAME)),NGBC,KOF XI)
DC_DRIVER ?= megavolt
REF ?=
# NVRAM inicial (solo plantillas generadas): idioma en/es/ja y FREEPLAY=0 para pedir monedas
LANG_GAME ?= en
FREEPLAY ?= 1
G = dreamcast/gdi-from-rom
# Con plantillas extraídas de un GDI se usan; si no, se generan desde las ROM (experimental)
TEMPLATES ?= $(if $(filter-out kofxi,$(GAME)),generated,$(if $(wildcard $(G)/templates/track03_head.bin.xz),reference,generated))
FMEM1 = build/gdi-from-rom/cache/ax3201p01.fmem1.dec
# Ejecuta el comando con el entorno de KOS cargado, si existe (sh-elf para el driver propio y sus pruebas)
KOSENV = bash -c '[ -f tools/kos/environ.sh ] && source tools/kos/environ.sh >/dev/null 2>&1; exec "$$@"' kos

.PHONY: help dc-roms dc-conversion dc-templates dc-loader dc-gdi dc-test web-site web-test web-assets clean need-ref

help:
	@echo "GAME=kofxi|ngbc                   juego para dc-roms, dc-loader, dc-gdi y web-test (ahora: $(GAME))"
	@echo "make dc-roms                      descifra y verifica las ROM de $(ROM_DIR)/"
	@echo "make dc-conversion REF=<GDI>      vuelve a extraer la conversión AW->DC (ya incluida) desde tu copia del port"
	@echo "make dc-templates REF=<GDI>       extrae las plantillas del disco"
	@echo "make dc-gdi                       arma el disco en $(DC_OUT) (plantillas: $(TEMPLATES))"
	@echo "make dc-loader                    compila solo el loader"
	@echo "make dc-test                      pruebas en el PC; omiten lo que falte"
	@echo "make web-site                     builder web estático en build/site"
	@echo "make web-test [WEB_REF=<GDI>]     núcleo web contra las ROM (y contra un GDI de Python)"
	@echo "make web-assets                   regenera web/assets (loader con portada y sin Mad Gear, IP.BIN)"

need-ref:
	@test -n "$(REF)" || { echo "falta REF=<carpeta del GDI de referencia>"; exit 1; }

dc-roms:
	$(PYTHON) -I $(G)/roms.py --game $(GAME) --roms "$(ROM_DIR)"

dc-conversion: need-ref dc-roms
	$(PYTHON) -I $(G)/dc_conversion.py extract --fmem1-dec $(FMEM1) --track04 "$(REF)/track04.iso" --out $(G)/dc_conversion.json

dc-templates: need-ref
	$(PYTHON) -I $(G)/extract_templates.py --ref "$(REF)"

dc-loader:
	bash -c 'source tools/kos/environ.sh >/dev/null 2>&1 && make -C dreamcast/loader GAME=$(GAME) clean all'

dc-gdi:
	$(KOSENV) $(PYTHON) -I $(G)/build_all.py --game $(GAME) --roms "$(ROM_DIR)" --out "$(DC_OUT)" --volume "$(DC_VOLUME)" --driver "$(DC_DRIVER)" --templates "$(TEMPLATES)" --lang "$(LANG_GAME)" $(if $(filter 0,$(FREEPLAY)),--no-freeplay)

dc-test:
	mkdir -p build
	@if [ -f $(G)/dc_conversion.json ] && [ -f $(FMEM1) ]; then \
	  $(PYTHON) -I $(G)/dc_conversion.py apply --fmem1-dec $(FMEM1) --out build/track04_original.iso && \
	  KOFXI_TRACK04=build/track04_original.iso $(PYTHON) -I -W ignore dreamcast/button-layer/test_layer.py; \
	else \
	  echo "OMITIDO: pruebas sobre el juego real (faltan la conversión o las ROM descifradas)"; \
	  $(PYTHON) -I -W ignore dreamcast/button-layer/test_layer.py; \
	fi
	$(PYTHON) -I dreamcast/loader/gen_layer_header.py dreamcast/loader/layer_data.h
	gcc -Wall -o build/test_apply dreamcast/loader/test_apply.c && $(PYTHON) -I dreamcast/loader/test_builder.py build/test_apply
	gcc -o build/test_store dreamcast/loader/test_store.c && build/test_store
	gcc -Wall -o build/test_vmu dreamcast/loader/test_vmu.c && build/test_vmu
	$(PYTHON) -I dreamcast/loader/gen_layer_header.py dreamcast/loader/layer_data_ngbc.h ngbc
	gcc -DGAME_NGBC -o build/test_store_ngbc dreamcast/loader/test_store.c && build/test_store_ngbc
	gcc -DGAME_NGBC -Wall -o build/test_vmu_ngbc dreamcast/loader/test_vmu.c && build/test_vmu_ngbc
	$(PYTHON) -I dreamcast/games/ngbc/test_ngbc.py
	$(PYTHON) -I $(G)/test_gdi_from_rom.py
	$(KOSENV) $(PYTHON) -I $(G)/test_dc_conversion_asm.py
	$(PYTHON) -I $(G)/test_gdrom_bench.py
	$(KOSENV) $(PYTHON) -I $(G)/test_own_driver.py
	$(PYTHON) -I $(G)/test_music_pack.py
	$(PYTHON) -I $(G)/test_nvram.py

# Builder web: solo estáticos. web/assets trae el loader compilado y el IP.BIN; dc_conversion.json se copia al armar el sitio.
SITE ?= build/site
web-site:
	rm -rf $(SITE) && mkdir -p $(SITE)/assets
	cp web/index.html web/style.css web/app.js web/worker.js web/core.js web/zip.js $(SITE)/
	cp web/assets/IP.BIN web/assets/1ST_READ.BIN $(G)/dc_conversion.json $(G)/nvram_unlocked.bin $(SITE)/assets/
	mkdir -p $(SITE)/assets/ngbc
	cp web/assets/ngbc/IP.BIN web/assets/ngbc/1ST_READ.BIN dreamcast/games/ngbc/receita.json dreamcast/games/ngbc/nvram.bin $(SITE)/assets/ngbc/
	touch $(SITE)/.nojekyll

web-test:
	GAME=$(GAME) LANG_GAME=$(LANG_GAME) FREEPLAY=$(FREEPLAY) node web/test_core.mjs "$(ROM_DIR)" $(WEB_REF)

web-assets:
	test ! -e dreamcast/loader/madgear_data.h || { echo "quita madgear_data.h: el loader web va sin Mad Gear"; exit 1; }
	$(PYTHON) -I -c 'import PIL' || { echo "falta Pillow: el loader web lleva la portada"; exit 1; }
	bash -c 'source tools/kos/environ.sh >/dev/null 2>&1 && make -C dreamcast/loader clean all && make -C dreamcast/loader GAME=ngbc clean all'
	cp dreamcast/loader/build/1ST_READ.BIN web/assets/
	mkdir -p web/assets/ngbc && cp dreamcast/loader/build_ngbc/1ST_READ.BIN web/assets/ngbc/
	tools/kos/utils/makeip/makeip -f -g "KING OF FIGHTERS XI" -c HOMEBREW -i GD-ROM1/1 -p 0619810 -d 20261201 web/assets/IP.BIN >/dev/null
	tools/kos/utils/makeip/makeip -f -g "NEOGEO BATTLE COLISEUM" -c HOMEBREW -i GD-ROM1/1 -p 0619810 -d 20261224 web/assets/ngbc/IP.BIN >/dev/null

clean:
	rm -rf build dreamcast/loader/build dreamcast/loader/build_* dreamcast/loader/*.o dreamcast/loader/*.elf dreamcast/loader/layer_data*.h
