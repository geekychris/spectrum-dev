/* banktest - sdk/include/zxbank.h on the Next: banked code and data, the
   resident trampoline, bank-to-bank calls through it, a table in a bank.
   Logs ZX:DONE when every check passes, ZX:FAIL <check> otherwise. */
#include <stdint.h>
#include <arch/zxn.h>
#include "zxgame.h"
#include "nextgfx.h"
#include "zxlog.h"
#include "zxbank.h"
#include "banked.h"

static uint8_t bad;

static void check(const char *name, uint16_t got, uint16_t want)
{
    zx_log("bank: %s %u (want %u)\n", name, got, want);
    if (got != want) { zx_log("ZX:FAIL %s\n", name); bad = 1; }
}

static uint16_t ref_sum(void)
{
    uint16_t i, s = 0;
    for (i = 0; i < 12288; i++) s = s * 31 + (uint8_t)(i * 7 + (i >> 8));
    return s;
}

int main(void)
{
    uint16_t s;
    next_init();
    frame_init();
    check("rom mapped", bank_mapped(), 0xFFFF);
    check("a_mul3", bank_call(40, a_mul3, 1000), 3000);
    check("rom back", bank_mapped(), 0xFFFF);
    check("a data", bank_call(40, a_calls, 0), 8);
    check("b_add100", bank_call(41, b_add100, 5), 105);
    check("a via b", bank_call(40, a_via_b, 20), 121);
    BANK_MAP(42);
    check("map 42", bank_mapped(), 0x5455);
    table_fill();
    s = table_sum();
    BANK_ROM();
    check("table", s, ref_sum());
    check("bank 41 kept", bank_call(41, b_add100, 1), 101);
    BANK_MAP(42);
    check("table kept", table_sum(), s);
    BANK_ROM();
    if (!bad) zx_log("ZX:DONE\n");
    for (;;) frame_wait();
}
