# Host tests for the 6502 core's C maths: `make -C 6502/tests` (cc, no cc65).
# Two builds: the host's view of fix16.h (inline 64-bit fmul/fdiv) and
# FIX16_6502_C (the C the 6502 runs, checked bit for bit against 64 bits).
# mul.s is 6502 assembly: host_mul.c gives its documented results in C.

CC      ?= cc
CFLAGS  ?= -O2 -Wall -Wextra -Wno-unused-parameter
CORE    := ..
SRCS    := $(CORE)/src/fix88.c $(CORE)/src/fix88_tab.c $(CORE)/src/isqrt16.c $(CORE)/src/fixmath.c \
           $(CORE)/src/rnd.c $(CORE)/src/vec3.c $(CORE)/src/fix16.c $(CORE)/src/fix16_tab.c \
           $(CORE)/src/fix16_atan.c $(CORE)/src/fix16_exp.c $(CORE)/src/fix16_hyp3.c \
           host_mul.c test_core.c
# cc65 keywords the headers use
DEFS    := -D__fastcall__= -D__cdecl__= -I$(CORE)/include
OUT     ?= build

all: test

$(OUT)/core_host: $(SRCS) $(wildcard $(CORE)/include/*.h) $(CORE)/src/fix16_model.h
	@mkdir -p $(OUT)
	$(CC) $(CFLAGS) $(DEFS) -o $@ $(SRCS) -lm

$(OUT)/core_6502c: $(SRCS) $(wildcard $(CORE)/include/*.h) $(CORE)/src/fix16_model.h
	@mkdir -p $(OUT)
	$(CC) $(CFLAGS) $(DEFS) -DFIX16_6502_C -o $@ $(SRCS) -lm

test: $(OUT)/core_host $(OUT)/core_6502c
	$(OUT)/core_host
	$(OUT)/core_6502c

clean:
	rm -rf $(OUT)

.PHONY: all test clean
