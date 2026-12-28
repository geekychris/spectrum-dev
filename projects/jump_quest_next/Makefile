NAME   := jump_quest_next
TARGET := zxn
ZX_SDK ?= ../../sdk
# the game's logic, levels, tune and demo routes are the 48K project's (shared)
EXTRA_CFLAGS := -I../jump_quest/src
# memory map: src/main.c. The logic in bank 16 (mapped for good), the pictures in bank 17 (sdk/include/zxbank.h)
BANKED := jq_shared.c:16 levels_data_shared.c:16 music_data_shared.c:16 gfx_next.c:17
include $(ZX_SDK)/project.mk
