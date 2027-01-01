NAME   := ridge_runner
TARGET := zxn
ZX_SDK ?= ../../sdk
# memory map: src/main.c. The rules, the view and the front end each in a 16K bank at 0x0000 (sdk/include/zxbank.h)
BANKED := rr_core.c:16 view.c:17 front.c:18
include $(ZX_SDK)/project.mk
