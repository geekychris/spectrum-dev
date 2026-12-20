NAME   := dbtest
TARGET := zx
# Debug build: no optimiser (-O0) and zcc -debug, so the .map carries C line symbols
# (__C_LINE_*) and the DevBench debugger can show and step C source.
DEBUG  := 1
EXTRA_CFLAGS  := -debug
EXTRA_LDFLAGS := -debug
ZX_SDK ?= ../../sdk
include $(ZX_SDK)/project.mk
