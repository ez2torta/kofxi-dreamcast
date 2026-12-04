# KOF XI Atomiswave -> GDI de Dreamcast. Ver README.md.
PYTHON ?= python3
ROM_DIR ?= roms
DC_OUT ?= build/gdi-kofxi
DC_VOLUME ?= KOF XI
DC_DRIVER ?= megavolt
REF ?=
G = dreamcast/gdi-from-rom
# Con plantillas extraídas de un GDI se usan; si no, se generan desde las ROM (experimental)
TEMPLATES ?= $(if $(wildcard $(G)/templates/track03_head.bin.xz),reference,generated)
FMEM1 = build/gdi-from-rom/cache/ax3201p01.fmem1.dec
# Ejecuta el comando con el entorno de KOS cargado, si existe (sh-elf para el driver propio y sus pruebas)
KOSENV = bash -c '[ -f tools/kos/environ.sh ] && source tools/kos/environ.sh >/dev/null 2>&1; exec "$$@"' kos

.PHONY: help dc-roms dc-conversion dc-templates dc-loader dc-gdi dc-test clean need-ref

help:
	@echo "make dc-roms                      descifra y verifica las ROM de $(ROM_DIR)/"
	@echo "make dc-conversion REF=<GDI>      vuelve a extraer la conversión AW->DC (ya incluida) desde tu copia del port"
	@echo "make dc-templates REF=<GDI>       extrae las plantillas del disco"
	@echo "make dc-gdi                       arma el disco en $(DC_OUT) (plantillas: $(TEMPLATES))"
	@echo "make dc-loader                    compila solo el loader"
	@echo "make dc-test                      pruebas en el PC; omiten lo que falte"

need-ref:
	@test -n "$(REF)" || { echo "falta REF=<carpeta del GDI de referencia>"; exit 1; }

dc-roms:
	$(PYTHON) -I $(G)/roms.py --roms "$(ROM_DIR)"

dc-conversion: need-ref dc-roms
	$(PYTHON) -I $(G)/dc_conversion.py extract --fmem1-dec $(FMEM1) --track04 "$(REF)/track04.iso" --out $(G)/dc_conversion.json

dc-templates: need-ref
	$(PYTHON) -I $(G)/extract_templates.py --ref "$(REF)"

dc-loader:
	bash -c 'source tools/kos/environ.sh >/dev/null 2>&1 && make -C dreamcast/loader clean all'

dc-gdi:
	$(KOSENV) $(PYTHON) -I $(G)/build_all.py --roms "$(ROM_DIR)" --out "$(DC_OUT)" --volume "$(DC_VOLUME)" --driver "$(DC_DRIVER)" --templates "$(TEMPLATES)"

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
	$(PYTHON) -I $(G)/test_gdi_from_rom.py
	$(KOSENV) $(PYTHON) -I $(G)/test_dc_conversion_asm.py
	$(PYTHON) -I $(G)/test_gdrom_bench.py
	$(KOSENV) $(PYTHON) -I $(G)/test_own_driver.py
	$(PYTHON) -I $(G)/test_music_pack.py

clean:
	rm -rf build dreamcast/loader/build dreamcast/loader/*.o dreamcast/loader/loader.elf dreamcast/loader/layer_data.h
