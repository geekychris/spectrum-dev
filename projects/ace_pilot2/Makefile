NAME   := ace_pilot2
TARGET := zxn
ZX_SDK ?= ../../sdk
# memory map: src/main.c. The original's ap_core.c in six 16K banks at 0x0000 (src/ap_tramp.c), the view and the
# front end in one each (sdk/include/zxbank.h)
BANKED := ap_fly.c:16 ap_pilot.c:17 ap_bot.c:18 ap_mission.c:19 render.c:20 ap_guns.c:21 ap_tick.c:23 front.c:22 ap_text.c:22
BANKED_BSS := render.c:20
include $(ZX_SDK)/project.mk
