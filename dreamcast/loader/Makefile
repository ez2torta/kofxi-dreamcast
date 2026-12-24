# Loader mínimo. Uso: source tools/kos/environ.sh && make -C dreamcast/loader
# handoff.S viene de naomi-dc-port-kit / senkosp2dreamcast (MIT, copia en third_party/naomi-dc-port-kit; ver NOTICE.md).
KIT ?= $(CURDIR)/../../third_party/naomi-dc-port-kit
KOS_PIN ?= 705c8629
TARGET = loader.elf
OBJS = main.o handoff.o cover.o
CFLAGS += $(if $(LOADER_MENU),-DLOADER_MENU=$(LOADER_MENU),)
CFLAGS += $(if $(LOADER_STAGE),-DLOADER_STAGE=$(LOADER_STAGE),)
CFLAGS += $(if $(INTRO_TOGGLE),-DINTRO_TOGGLE=$(INTRO_TOGGLE),)
.DEFAULT_GOAL := all
all: build/1ST_READ.BIN
include $(KOS_BASE)/Makefile.rules
layer_data.h: gen_layer_header.py ../button-layer/layer.py ../button-layer/layouts.json
	python3 -I gen_layer_header.py $@
main.o: main.c apply_layer.h layer_data.h madgear_opt.h $(wildcard madgear_data.h) menu_draw.h layout_store.h vmu_io.h vmu_logo.h
	kos-cc $(CFLAGS) -c main.c -o $@
# La portada se convierte desde assets/cover_src.jpg (necesita Pillow). Sin Pillow ni fuente, el loader se compila sin portada.
cover.o: $(wildcard assets/cover_src.jpg) make_cover.py
	mkdir -p build
	if [ -f assets/cover_src.jpg ]; then \
	  if python3 -I -c 'import PIL' 2>/dev/null; then python3 -I make_cover.py assets/cover_src.jpg assets/cover.rgb565; \
	  else echo "AVISO: sin Pillow, el loader no lleva portada" >&2; rm -f assets/cover.rgb565; fi; fi
	if [ -f assets/cover.rgb565 ]; then cp assets/cover.rgb565 build/cover.rgb565; else printf '\0' > build/cover.rgb565; fi
	cd build && sh-elf-objcopy -I binary -O elf32-shl -B sh4 \
	  --redefine-sym _binary_cover_rgb565_start=_cover_bin --redefine-sym _binary_cover_rgb565_end=_cover_bin_end \
	  cover.rgb565 ../cover.o
handoff.o: $(KIT)/loader/handoff.S
	kos-cc -c $< -o $@
$(TARGET): $(OBJS) | kos-pin-check
	kos-cc -o $@ $(OBJS)
kos-pin-check:
	@h=$$(git -C $(KOS_BASE) rev-parse HEAD); case $$h in $(KOS_PIN)*) ;; *) echo "KOS en $$h, se fija $(KOS_PIN)" >&2; exit 1;; esac
build/1ST_READ.BIN: $(TARGET)
	mkdir -p build
	sh-elf-objcopy -R .stack -O binary $< $@
clean:
	rm -f $(TARGET) $(OBJS) layer_data.h; rm -rf build
.PHONY: all clean kos-pin-check
