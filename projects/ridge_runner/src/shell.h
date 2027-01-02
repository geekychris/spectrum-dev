/*
 * shell.h - what the front end (front.c, bank 18) and the resident main loop
 * (main.c) share. The rules (bank 16), the view (bank 17) and the front end
 * all sit at 0x0000, so the front end reaches the others only through the
 * resident wrappers here, which map the bank and put the front end's back.
 */
#ifndef RR_SHELL_H
#define RR_SHELL_H

#include <stdint.h>
#include "rr.h"

#define BANK_RULES 16
#define BANK_VIEW  17
#define BANK_FRONT 18

#define LIVES 3                         /* port: a race lost (the clock, or not qualifying) costs one */

enum { ST_TITLE, ST_COUNT, ST_RACE, ST_LOST, ST_OVER, ST_ENTRY, ST_TABLE };

/* test.py reads it by symbol */
typedef struct {
    uint8_t state, lives, track, autopilot;
    uint8_t gate, place, won, boosting;
    int32_t score, z, ticks;
} Probe;

extern RRGame g;
extern Probe rr_probe;
extern uint8_t autopilot;

/* the wrappers (main.c) */
void rules_new(uint32_t seed, uint8_t track);
void rules_tick(unsigned in);
unsigned rules_bot(void);
void rules_retry(void);                 /* the same track again, the score kept */
uint8_t rules_place(void);

/* the front end (bank 18) */
void front_init(const uint8_t *font);
void front_frame(uint8_t ticks);        /* `ticks` rules ticks have passed */
void front_draw(void);                  /* the text over the view */

#endif
