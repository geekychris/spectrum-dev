#ifndef BANKED_H
#define BANKED_H
#include <stdint.h>
uint16_t a_mul3(uint16_t x);            /* bank 40 */
uint16_t a_calls(uint16_t unused);
uint16_t a_via_b(uint16_t x);
uint16_t b_add100(uint16_t x);          /* bank 41 */
extern uint8_t big[12288];              /* bank 42 (table.c's code is resident) */
void table_fill(void);
uint16_t table_sum(void);
#endif
