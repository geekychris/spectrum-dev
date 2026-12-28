NAME   := banktest
TARGET := zxn
ZX_SDK ?= ../../sdk
# two files in two banks, both linked at 0x0000; a table in a third bank (sdk/include/zxbank.h)
BANKED     := bank_a.c:40 bank_b.c:41
BANKED_BSS := table.c:42
include $(ZX_SDK)/project.mk
