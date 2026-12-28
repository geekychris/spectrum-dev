/* banktest: a 12K table in bank 42 (uninitialised: set at start-up) */
#include <stdint.h>
#include "banked.h"

uint8_t big[12288];

void table_fill(void)
{
    uint16_t i;
    for (i = 0; i < sizeof(big); i++) big[i] = (uint8_t)(i * 7 + (i >> 8));
}

uint16_t table_sum(void)
{
    uint16_t i, s = 0;
    for (i = 0; i < sizeof(big); i++) s = s * 31 + big[i];
    return s;
}
