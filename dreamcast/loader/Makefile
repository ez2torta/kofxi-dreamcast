# Loader mínimo. Uso: source tools/kos/environ.sh && make -C dreamcast/loader [GAME=ngbc]
# KOF XI (por defecto): build/1ST_READ.BIN; NGBC: build_ngbc/1ST_READ.BIN. No compilar los dos a la vez (comparten handoff.o).
# handoff.S viene de naomi-dc-port-kit / senkosp2dreamcast (MIT, copia en third_party/naomi-dc-port-kit; ver NOTICE.md).
KIT ?= $(CURDIR)/../../third_party/naomi-dc-port-kit
KOS_PIN ?= 705c8629
GAME ?= kofxi
X = $(if $(filter kofxi,$(GAME)),,_$(GAME))
TARGET = loader$(X).elf
OBJS = main$(X).o handoff.o cover$(X).o
DATA = layer_data$(X).h
COVER = cover$(if $(X),$(X),_src).jpg
CFLAGS += $(if $(filter ngbc,$(GAME)),-DGAME_NGBC=1,)
CFLAGS += $(if $(LOADER_MENU),-DLOADER_MENU=$(LOADER_MENU),)
CFLAGS += $(if $(LOADER_STAGE),-DLOADER_STAGE=$(LOADER_STAGE),)
CFLAGS += $(if $(INTRO_TOGGLE),-DINTRO_TOGGLE=$(INTRO_TOGGLE),)
.DEFAULT_GOAL := all
all: build$(X)/1ST_READ.BIN
include $(KOS_BASE)/Makefile.rules
$(DATA): gen_layer_header.py $(wildcard ../button-layer/*.py ../games/$(GAME)/layer.py) ../button-layer/layouts.json
	python3 -I gen_layer_header.py $@ $(GAME)
main$(X).o: main.c $(DATA) $(wildcard *.h)
	kos-cc $(CFLAGS) -c main.c -o $@
# La portada se convierte desde assets/cover_src.jpg (NGBC: assets/cover_ngbc.jpg, no incluida); necesita Pillow. Sin Pillow ni fuente, el
# loader se compila sin portada.
cover$(X).o: $(wildcard assets/$(COVER)) make_cover.py
	mkdir -p build$(X)
	rm -f build$(X)/cover.rgb565
	if [ -f assets/$(COVER) ]; then \
	  if python3 -I -c 'import PIL' 2>/dev/null; then python3 -I make_cover.py assets/$(COVER) build$(X)/cover.rgb565; \
	  else echo "AVISO: sin Pillow, el loader no lleva portada" >&2; fi; fi
	if [ ! -f build$(X)/cover.rgb565 ]; then printf '\0' > build$(X)/cover.rgb565; fi
	cd build$(X) && sh-elf-objcopy -I binary -O elf32-shl -B sh4 \
	  --redefine-sym _binary_cover_rgb565_start=_cover_bin --redefine-sym _binary_cover_rgb565_end=_cover_bin_end \
	  cover.rgb565 ../cover$(X).o
handoff.o: $(KIT)/loader/handoff.S
	kos-cc -c $< -o $@
$(TARGET): $(OBJS) | kos-pin-check
	kos-cc -o $@ $(OBJS)
kos-pin-check:
	@h=$$(git -C $(KOS_BASE) rev-parse HEAD); case $$h in $(KOS_PIN)*) ;; *) echo "KOS en $$h, se fija $(KOS_PIN)" >&2; exit 1;; esac
build$(X)/1ST_READ.BIN: $(TARGET)
	mkdir -p build$(X)
	sh-elf-objcopy -R .stack -O binary $< $@
clean:
	rm -f $(TARGET) $(OBJS) $(DATA); rm -rf build$(X)
.PHONY: all clean kos-pin-check
