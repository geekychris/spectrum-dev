/*
 * shell.h - what the front end (front.c, bank 22) and the resident main loop
 * (main.c) share. The simulation's functions (ap.h) may be called from any
 * bank: ap_tick is resident, the rest go through ap_tramp.c.
 */
#ifndef AP_SHELL_H
#define AP_SHELL_H

#include <stdint.h>
#include "ap.h"

/* the game (5K) is too big for the main memory: it has 8K page GAME_PAGE, in
   MMU slot 2 (0x4000) for good (the tilemap's writes put the slot back) */
#define GAME_PAGE 48                    /* clear of Layer 2 and the banks 16-23 (pages 32-47) */
#define g (*(APGame *)0x4000)
typedef char ap_game_fits[sizeof(APGame) <= 8192 ? 1 : -1];

#define BANK_VIEW  20
#define BANK_FRONT 22

enum { ST_TITLE, ST_BRIEF, ST_FLY, ST_DEBRIEF, ST_OVER, ST_ENTRY, ST_TABLE };

/* test.py reads it by symbol */
typedef struct {
    uint8_t state, lives, mission, autopilot;
    uint8_t phase, hp, won, over;
    int32_t score, tick, alt;
} Probe;

extern Probe ap_probe;
extern uint8_t autopilot;
extern uint8_t title_mission;           /* flown behind the title: test.py sets it */

/* the front end (bank 22) */
void front_init(const uint8_t *font);
void front_frame(uint8_t ticks);        /* `ticks` ticks of 40 ms have passed */
void front_draw(void);                  /* the text over the view */

#endif
