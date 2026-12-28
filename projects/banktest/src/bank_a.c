/* banktest: code and initialised data in bank 40, at 0x0000 */
#include <stdint.h>
#include "zxbank.h"
#include "banked.h"

static const char tag[] = "A";
static uint16_t calls = 7;              /* initialised data: in bank 40 */

uint16_t a_mul3(uint16_t x)
{
    calls++;
    return (uint16_t)(x * 3 + (uint8_t)tag[0] - 'A');
}

uint16_t a_calls(uint16_t unused)
{
    (void)unused;
    return calls;
}

/* code in one bank calling another bank through the resident trampoline */
uint16_t a_via_b(uint16_t x)
{
    uint16_t r = bank_call(41, b_add100, x);
    return r + (bank_mapped() == 0x5051 ? 1 : 0);   /* bank 40 is back: pages 80, 81 */
}
