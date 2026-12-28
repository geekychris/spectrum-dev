/* banktest: bank 41, at 0x0000 too */
#include <stdint.h>
#include "banked.h"

static uint16_t base = 100;

uint16_t b_add100(uint16_t x)
{
    return x + base;
}
