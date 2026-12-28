/*
 * zxbank.h - banked builds on the Next: code and data in 16K RAM banks
 * mapped at 0x0000-0x3FFF (MMU slots 0 and 1) while they run.
 *
 * Main memory (0x8000-0xEFFF, below frame_init's IM 2 table) holds about
 * 28K. A program bigger than that puts files in banks from its Makefile:
 *
 *   BANKED     := rules.c:40 view.c:41   # code, constants, initialised data
 *   BANKED_BSS := world.c:42             # uninitialised variables (tables)
 *
 * project.mk compiles each file into its bank's sections, links them at
 * 0x0000 (CRT_ORG_BANK_n = 2n << 16), checks each bank fits, prints the
 * memory map after the link and rebuilds the objects when these lists
 * change. A file may be in both lists with the same bank.
 *
 * Calling into a bank:
 *
 *   r = bank_call(40, rules_tick, arg);  // map bank 40 at 0x0000, call
 *                                        // uint16_t rules_tick(uint16_t),
 *                                        // put the old mapping back
 *   BANK_MAP(42); ...; BANK_ROM();       // or map it by hand
 *
 * bank_call is resident (main memory) and puts back whatever slots 0-1
 * held, so code in one bank can call code in another through it, and the
 * ROM (0xFF) comes back after a call made with the ROM mapped.
 *
 * Rules (CLAUDE.md "Rules learned the hard way"):
 *   - Banked code calls resident code or bank_call, never a function of
 *     another bank directly (both sit at 0x0000).
 *   - A banked file's variables (initialised ones always, uninitialised
 *     ones with BANKED_BSS) are only there while its bank is mapped: copy
 *     what other code needs while it is in. --bssseg variables are not
 *     cleared by the .nex loader: set them at start-up.
 *   - l2_init, l2_clear, dma_copy_banks, dma_fill_banks and l2_copy_to_back
 *     map slots 0-1 and give them back to the ROM: don't call them from
 *     banked code, and map the bank again after them.
 *   - Pick banks clear of Layer 2 (16K banks 9-14 after NextZXOS boots) and
 *   of each other's 8K pages (page n is half of bank n / 2).
 *
 * Test: projects/banktest.
 */
#ifndef ZXBANK_H
#define ZXBANK_H

#include <stdint.h>
#include <arch/zxn.h>

/* map 16K bank `bank` (8K pages 2 * bank, 2 * bank + 1) at 0x0000 */
#define BANK_MAP(bank) do { ZXN_WRITE_MMU0((uint8_t)((bank) * 2)); ZXN_WRITE_MMU1((uint8_t)((bank) * 2 + 1)); } while (0)
/* the ROM back at 0x0000 */
#define BANK_ROM() do { ZXN_WRITE_MMU0(0xFF); ZXN_WRITE_MMU1(0xFF); } while (0)

/* map `bank` at 0x0000, call fn(arg), put slots 0-1 back as they were;
   returns fn's result. fn may be declared uint16_t f(uint16_t) or
   void f(void) (the argument is then ignored, the result garbage). */
extern uint16_t bank_call(uint16_t bank, void *fn, uint16_t arg);

/* the pages in MMU slots 0 and 1 now (slot 0 in the high byte) */
extern uint16_t bank_mapped(void);

#endif
