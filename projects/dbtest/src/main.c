/*
 * dbtest - the program the DevBench debugger's tests drive (docs/DEBUGGER.md).
 *
 * A recursive fib() to step over/out of, a counter global to watch, a C->asm call
 * (helper_scale in helper.asm), a border that follows the counter, and zx_log lines.
 * Build it with ./zx build dbtest (Makefile: -O0 -debug, so the map has C line info).
 */
#include <stdint.h>
#include <intrinsic.h>
#include <arch/zx.h>
#include "zxlog.h"
#include "zxtext.h"

uint16_t counter;           /* ++ once per frame: watch/conditional-break on it */
uint16_t fib_result;        /* fib(8) = 21 */
uint8_t scaled;             /* helper_scale(counter & 15) */

extern uint8_t helper_scale(uint8_t v) __z88dk_fastcall;     /* src/helper.asm */

uint16_t fib(uint8_t n)
{
    if (n < 2)
        return n;
    return fib(n - 1) + fib(n - 2);
}

static void tick(void)
{
    counter++;
    fib_result = fib(8);
    scaled = helper_scale((uint8_t)(counter & 15));
    zx_border((uint8_t)(counter & 7));
}

int main(void)
{
    zx_cls(PAPER_WHITE | INK_BLACK);
    zx_print_at(2, 2, "dbtest: debugger test program");
    zx_log("dbtest: ready\n");
    intrinsic_ei();                       /* ROM IM1 interrupt: HALT waits for the frame */
    for (;;) {
        intrinsic_halt();
        tick();
        if ((counter & 63) == 0)
            zx_log("dbtest: counter=%u fib=%u scaled=%u\n", (unsigned)counter, (unsigned)fib_result,
                   (unsigned)scaled);
    }
}
