NAME   := voxeltest
TARGET := zxn
ZX_SDK ?= ../../sdk
# the 16K height map in bank 20 at 0x0000 (sdk/include/zxbank.h); main.c maps it
BANKED_BSS := heights.c:20
include $(ZX_SDK)/project.mk
