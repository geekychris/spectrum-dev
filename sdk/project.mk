# Shared build rules for Spectrum projects in this repo (z88dk, newlib).
#
# A project Makefile is just:
#
#   NAME   := mygame
#   TARGET := zx          # zx = 48K/128K Spectrum (.tap), zxn = Spectrum Next (.nex)
#   include ../../sdk/project.mk
#
# Layout:
#
#   src/*.c src/*.asm  -> compiled (zsdcc, -clib=sdcc_ix) and linked
#   zpragma.inc        -> optional CRT pragmas (stack, heap, printf converters...)
#
# sdk/src/*.c *.asm (zx_log; see sdk/include/zxlog.h) is linked into every
# project.
#
# Outputs:  build/<NAME>.tap   (TARGET=zx: BASIC loader + code, autoloads)
#           build/<NAME>.nex   (TARGET=zxn: loads directly on the Next)
#           build/<NAME>.map   symbols (./zx and the MCP tools read it)
#
# OUTPUT := bin (TARGET=zxn) makes build/<NAME>.bin instead: plain code at ORG
#              to load from BASIC and run with USR (the crt returns to BASIC;
#              projects/arcade). nextbasic.py's plus3dos_code() adds the header.
#
# Overridable: ORG (default 32768), STARTUP (default 31 = no terminal; 0 = 32x24
#              printf terminal, about 2 KB more), OPT, CLIB, EXTRA_CFLAGS,
#              EXTRA_LDFLAGS, EXTRA_OBJS, DEBUG=1 (-O0 and no optimiser),
#              ZX_NO_LOG=1 (compile zx_log calls out)
#
# ASSEMBLER=sjasmplus switches to a pure-assembly project (see above).
#
# Run via bin/zx-make (or ./zx build), which supplies the toolchain.

ifndef NAME
$(error set NAME before including project.mk)
endif

SDK_DIR := $(patsubst %/,%,$(dir $(lastword $(MAKEFILE_LIST))))
# the Z80 CPU core (fixed point, random numbers, high scores, maze movement): retro-cores/z80,
# vendored with git subtree; its src/ is compiled into zxsdk.lib with sdk/src
RC_Z80  := $(SDK_DIR)/vendor/retro-cores/z80

TARGET  ?= zx
CLIB    ?= sdcc_ix
STARTUP ?= 31
ORG     ?= 32768
SRC_DIR ?= src
BUILD   ?= build
OBJDIR  := $(BUILD)/obj

ifeq ($(DEBUG),1)
OPT ?= -O0
else
OPT ?= -SO3
endif

# A build made by another toolchain is thrown away: make's timestamps don't see a compiler change,
# and `git clean -fd` keeps build/ (it is ignored), so a checkout that moved to a new z88dk image
# linked the objects its old z88dk had made (cpc-dev #11). build/toolchain.id holds the versions
# this build was made with.
TOOLCHAIN_ID := $(shell zcc 2>&1 | head -1) / $(shell sjasmplus --version 2>&1 | head -1)
ifneq ($(TOOLCHAIN_ID),$(shell cat $(BUILD)/toolchain.id 2>/dev/null))
$(shell rm -rf $(OBJDIR) $(BUILD)/*.lib $(addprefix $(BUILD)/$(NAME).,tap nex bin sna map sym sld lst) \
          $(BUILD)/$(NAME)_*.bin; \
        mkdir -p $(BUILD) && printf '%s' '$(TOOLCHAIN_ID)' > $(BUILD)/toolchain.id)
endif

ifeq ($(ASSEMBLER),sjasmplus)
# Pure assembly with sjasmplus: src/main.asm writes its own output with
# SAVESNA / SAVETAP / SAVENEX (path build/$(NAME).<ext>, see projects/asm48).
OUT := $(BUILD)/$(NAME).$(if $(filter zxn,$(TARGET)),nex,sna)
ASM_MAIN ?= $(SRC_DIR)/main.asm
.DEFAULT_GOAL := all
all: $(OUT)
	@echo "built $(OUT)"
$(OUT): $(wildcard $(SRC_DIR)/*.asm $(SRC_DIR)/*.inc $(SDK_DIR)/include/*.inc)
	mkdir -p $(BUILD)
	sjasmplus --nologo --fullpath -I$(SDK_DIR)/include --sym=$(BUILD)/$(NAME).sym --sld=$(BUILD)/$(NAME).sld \
	  --lst=$(BUILD)/$(NAME).lst -DNAME=$(NAME) $(EXTRA_ASFLAGS) $(ASM_MAIN)
clean:
	rm -rf $(BUILD)
.PHONY: all clean
else

ifeq ($(TARGET),zx)
OUT := $(BUILD)/$(NAME).tap
APPFLAGS := -create-app
else ifeq ($(TARGET)$(OUTPUT),zxnbin)
OUT := $(BUILD)/$(NAME).bin
APPFLAGS :=
else ifeq ($(TARGET),zxn)
OUT := $(BUILD)/$(NAME).nex
APPFLAGS := -subtype=nex -create-app
else
$(error TARGET must be zx or zxn, not $(TARGET))
endif

DEFS := $(if $(filter 1,$(ZX_NO_LOG)),-DZX_NO_LOG)
CFLAGS  = +$(TARGET) -vn -clib=$(CLIB) $(OPT) -I$(SRC_DIR) -I$(SDK_DIR)/include -I$(RC_Z80)/include $(DEFS) $(EXTRA_CFLAGS)
PRAGMAS = $(if $(wildcard zpragma.inc),-pragma-include:zpragma.inc)
LDFLAGS = +$(TARGET) -vn -clib=$(CLIB) -startup=$(STARTUP) -zorg=$(ORG) $(PRAGMAS) -m $(EXTRA_LDFLAGS)

SRCS := $(wildcard $(SRC_DIR)/*.c) $(wildcard $(SRC_DIR)/*.asm)
# The SDK goes into a library, so a program links only the modules it uses.
# sdk/src/next/ is only for the Next.
# sdk/src and the core's src/ as one list in file-name order (C, then asm): the library's object
# order from before the core moved out, so every game's binary stays byte-identical
sdk_names = $(sort $(notdir $(wildcard $(SDK_DIR)/src/*.$1) $(wildcard $(RC_Z80)/src/*.$1)))
sdk_path = $(firstword $(wildcard $(SDK_DIR)/src/$1 $(RC_Z80)/src/$1))
SDK_SRCS := $(foreach f,$(call sdk_names,c) $(call sdk_names,asm),$(call sdk_path,$f))
sdk_dups := $(filter $(notdir $(wildcard $(SDK_DIR)/src/*)),$(notdir $(wildcard $(RC_Z80)/src/*)))
ifneq ($(sdk_dups),)
$(error sdk/src and retro-cores/z80/src both have $(sdk_dups))
endif
ifeq ($(TARGET),zxn)
SDK_SRCS += $(wildcard $(SDK_DIR)/src/next/*.c) $(wildcard $(SDK_DIR)/src/next/*.asm)
endif
OBJS := $(patsubst $(SRC_DIR)/%,$(OBJDIR)/%.o,$(SRCS)) $(EXTRA_OBJS)
SDK_OBJS := $(patsubst $(SDK_DIR)/src/%,$(OBJDIR)/sdk/%.o,$(patsubst $(RC_Z80)/src/%,$(SDK_DIR)/src/%,$(SDK_SRCS)))
SDK_LIB := $(BUILD)/zxsdk.lib

# Banked builds (Next; sdk/include/zxbank.h): in the project Makefile, before the include,
#   BANKED     := file.c:N ...   the file's code, constants and initialised data in 16K bank N
#   BANKED_BSS := file.c:N ...   the file's uninitialised variables in bank N
# each linked at 0x0000 (CRT_ORG_BANK_N = 2N << 16), run with the bank mapped at 0x0000-0x3FFF.
# make doesn't rebuild an object when only its flags change: a change to these lists deletes the
# objects (build/banks.id), as a toolchain change does.
_zx_bfile = $(word 1,$(subst :, ,$(1)))
_zx_bnum  = $(word 2,$(subst :, ,$(1)))
$(foreach b,$(BANKED),$(eval $(OBJDIR)/$(call _zx_bfile,$(b)).o: EXTRA_CFLAGS += \
  --codesegBANK_$(call _zx_bnum,$(b)) --constsegBANK_$(call _zx_bnum,$(b)) --datasegBANK_$(call _zx_bnum,$(b))))
$(foreach b,$(BANKED_BSS),$(eval $(OBJDIR)/$(call _zx_bfile,$(b)).o: EXTRA_CFLAGS += --bsssegBANK_$(call _zx_bnum,$(b))))
_ZX_BANKS := $(sort $(foreach b,$(BANKED) $(BANKED_BSS),$(call _zx_bnum,$(b))))
ifneq ($(_ZX_BANKS),)
ifneq ($(TARGET),zxn)
$(error BANKED / BANKED_BSS are for TARGET := zxn)
endif
LDFLAGS += $(foreach n,$(_ZX_BANKS),-pragma-define:CRT_ORG_BANK_$(n)=$(shell echo $$(($(n) * 2 * 65536))))
endif
_ZX_BANKS_ID := $(strip $(BANKED)) / $(strip $(BANKED_BSS))
ifneq ($(_ZX_BANKS_ID),$(shell cat $(BUILD)/banks.id 2>/dev/null))
$(shell rm -rf $(OBJDIR) $(OUT); mkdir -p $(BUILD) && printf '%s' '$(_ZX_BANKS_ID)' > $(BUILD)/banks.id)
endif

.DEFAULT_GOAL := all
all: $(OUT)
	@echo "built $(OUT)"

$(OBJDIR) $(OBJDIR)/sdk $(OBJDIR)/sdk/next:
	mkdir -p $@

$(SDK_LIB): $(SDK_OBJS)
	z88dk-z80asm $(if $(filter zxn,$(TARGET)),-mz80n) -x$(BUILD)/zxsdk $(SDK_OBJS)

$(OUT): $(OBJS) $(SDK_LIB) $(wildcard zpragma.inc)
	zcc $(LDFLAGS) $(OBJS) -L$(BUILD) -lzxsdk -o $(BUILD)/$(NAME) $(APPFLAGS)
	@rm -f $(BUILD)/$(NAME)
	@if [ "$(OUTPUT)" = bin ]; then mv $(BUILD)/$(NAME)_CODE.bin $@; fi
	@# frame_init() puts the IM 2 table at 0xF000: code + data must end below it.
	@# A BSS moved below the code (zpragma CRT_ORG_BSS) must end before the code.
	@m=$(BUILD)/$(NAME).map; v() { awk -v s="$$1" '$$1 == s {print $$3}' $$m | tr -d '$$'; }; \
	 for s in __BSS_END_tail __DATA_END_tail; do e=$$(v $$s); \
	   if [ -n "$$e" ] && [ $$((0x$$e)) -gt $$((0xF000)) ]; then \
	     echo "error: $(NAME) ends at 0x$$e ($$s), above 0xF000 (frame_init's IM 2 table)"; rm -f $@; exit 1; fi; done; \
	 x=$$(grep -E 'code_l_xcc, [^ ]*/l/xcc/__(mod|div)' $$m | awk '{print $$1}' | tr '\n' ' '); \
	 if [ -n "$$x" ]; then echo "error: $(NAME) links z88dk's xcc $$x(register arguments: called from sdcc code they return the wrong value; see CLAUDE.md)"; rm -f $@; exit 1; fi; \
	 b=$$(v __BSS_head); be=$$(v __BSS_END_tail); c=$$(v __CODE_head); \
	 if [ -n "$$b" ] && [ $$((0x$$b)) -lt $$((0x$$c)) ] && [ $$((0x$$be)) -gt $$((0x$$c)) ]; then \
	   echo "error: $(NAME)'s BSS (0x$$b-0x$$be) runs into its code at 0x$$c"; rm -f $@; exit 1; fi
	@# Banked sections (--codesegBANK_n / PAGE_n) must fit their 16K bank / 8K page
	@# from where they are linked; the linker doesn't say when they overflow.
	@# SIZE_WARN_ONLY = 1 in a project's Makefile: a warning instead (a known overflow).
	@m=$(BUILD)/$(NAME).map; v() { awk -v s="$$1" '$$1 == s {print $$3}' $$m | tr -d '$$'; }; \
	 for s in $$(awk '$$1 ~ /^__(BANK|PAGE)_[0-9]+_size$$/ {print $$1}' $$m); do \
	   n=$${s%_size}; sz=$$(v $$s); hd=$$(v $${n}_head); \
	   case $$n in __BANK_*) u=16384;; *) u=8192;; esac; \
	   lim=$$((u - (0x$$hd & (u - 1)))); \
	   if [ $$((0x$$sz)) -gt $$lim ]; then \
	     if [ -n "$(SIZE_WARN_ONLY)" ]; then \
	       echo "warning: $(NAME): $${n#__} is $$((0x$$sz)) bytes, $$((0x$$sz - lim)) more than fits from 0x$$hd (what is past the end is read from whatever is mapped next)"; \
	     else echo "error: $(NAME): $${n#__} is $$((0x$$sz)) bytes, $$((0x$$sz - lim)) more than fits from 0x$$hd"; rm -f $@; exit 1; fi; fi; done
	@# The memory map, one line per part (resident code + data + BSS, each bank and page).
	@m=$(BUILD)/$(NAME).map; v() { awk -v s="$$1" '$$1 == s {print $$3}' $$m | tr -d '$$'; }; \
	 c=$$(v __CODE_head); e=$$(v __BSS_END_tail); d=$$(v __DATA_END_tail); \
	 [ -n "$$e" ] && [ $$((0x$$d)) -gt $$((0x$$e)) ] && e=$$d; \
	 if [ -n "$$c" ] && [ -n "$$e" ]; then echo "memory: $(NAME) resident 0x$$c-0x$$e ($$((0x$$e - 0x$$c)) bytes; $$((0xF000 - 0x$$e)) free below 0xF000)"; fi; \
	 for s in $$(awk '$$1 ~ /^__(BANK|PAGE)_[0-9]+_size$$/ {print $$1}' $$m); do \
	   n=$${s%_size}; sz=$$(v $$s); case $$n in __BANK_*) u=16384;; *) u=8192;; esac; \
	   [ $$((0x$$sz)) -gt 0 ] && echo "memory: $(NAME) $${n#__} $$((0x$$sz)) of $$u bytes from 0x$$(printf %04X $$((0x$$(v $${n}_head) & 0xFFFF)))"; done; true

# ZX_OBJ_CACHE=<dir>: projects share the SDK's C objects (tools/objcache.py; pr-check sets it)
SDK_CC = $(if $(ZX_OBJ_CACHE),ZX_TOOLCHAIN_ID='$(TOOLCHAIN_ID)' python3 $(SDK_DIR)/tools/objcache.py)

# every object depends on all headers: simple and safe for small projects
HDRS := $(wildcard $(SRC_DIR)/*.h) $(wildcard $(SDK_DIR)/include/*.h) $(wildcard $(RC_Z80)/include/*.h)

$(OBJDIR)/%.c.o: $(SRC_DIR)/%.c $(HDRS) | $(OBJDIR)
	zcc $(CFLAGS) -c $< -o $@

# binasm.py: z80asm needs about 10 KB of memory per byte of BINARY data; same object, without that
$(OBJDIR)/%.asm.o: $(SRC_DIR)/%.asm $(SDK_DIR)/tools/binasm.py | $(OBJDIR)
	python3 $(SDK_DIR)/tools/binasm.py $< $@ -- zcc $(CFLAGS) -c

$(OBJDIR)/sdk/%.c.o: $(SDK_DIR)/src/%.c $(HDRS) | $(OBJDIR)/sdk
	$(SDK_CC) zcc $(CFLAGS) -c $< -o $@

$(OBJDIR)/sdk/%.asm.o: $(SDK_DIR)/src/%.asm | $(OBJDIR)/sdk
	zcc $(CFLAGS) -c $< -o $@

$(OBJDIR)/sdk/%.c.o: $(RC_Z80)/src/%.c $(HDRS) | $(OBJDIR)/sdk
	zcc $(CFLAGS) -c $< -o $@

$(OBJDIR)/sdk/%.asm.o: $(RC_Z80)/src/%.asm | $(OBJDIR)/sdk
	zcc $(CFLAGS) -c $< -o $@

$(OBJDIR)/sdk/next/%.c.o: $(SDK_DIR)/src/next/%.c $(HDRS) | $(OBJDIR)/sdk/next
	$(SDK_CC) zcc $(CFLAGS) -c $< -o $@

$(OBJDIR)/sdk/next/%.asm.o: $(SDK_DIR)/src/next/%.asm | $(OBJDIR)/sdk/next
	zcc $(CFLAGS) -c $< -o $@

clean:
	rm -rf $(BUILD)

.PHONY: all clean

endif   # ASSEMBLER
