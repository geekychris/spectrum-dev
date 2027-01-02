/*
 * Ace Pilot 2 for the Spectrum Next - port of amiga_mcp/examples/ace_pilot2.
 *
 * The rules are the original's ap_core.c (25 ticks a second, tools/host_check.c),
 * in six banks; render.c draws the cockpit view on Layer 2, front.c the title,
 * the briefings, the HUD (tilemap) and the high scores. This file is the frame
 * loop.
 *
 * Memory (Makefile BANKED, sdk/include/zxbank.h):
 *   0x0000-0x3FFF  bank 16: ap_fly.c; 17: ap_pilot.c; 18: ap_bot.c;
 *                  19: ap_mission.c; 20: render.c; 21: ap_guns.c;
 *                  22: front.c, ap_text.c; 23: ap_tick.c; else the ROM
 *   0x4000-0x5FFF  page 48: the game (APGame); the tilemap is in bank 5,
 *                  mapped here only while it is written
 *   0x6000-0x7FFF  Layer 2's pages while drawing (l2poly, l2line)
 *   0x8000-0xEFFF  this, ap_data.c (tables), ap_tramp.c, ap_a3d.c,
 *                  the SDK, the game's variables
 *   0xF000-        the IM 2 table, the stack
 *   banks 9-14     Layer 2 (two 256 x 192 buffers)
 * Code in a bank reaches another bank only through main memory (ap_tramp.c).
 */
#include <stdint.h>
#include <string.h>
#include <arch/zxn.h>
#include "zxgame.h"
#include "zxbank.h"
#include "nextgfx.h"
#include "zxlog.h"
#include "render.h"
#include "shell.h"

Probe ap_probe;
uint8_t autopilot;
uint8_t title_mission = 1;

static uint16_t map(uint8_t bank) { uint16_t old = bank_mapped(); BANK_MAP(bank); return old; }
static void unmap(uint16_t old) { ZXN_WRITE_MMU0((uint8_t)(old >> 8)); ZXN_WRITE_MMU1((uint8_t)old); }

int main(void)
{
    uint8_t last, odd = 0;
    uint16_t old;
    uint8_t font[768];
    memcpy(font, (const void *)0x3D00, sizeof(font));   /* the ROM font, while the ROM is there */
    ZXN_WRITE_MMU2(GAME_PAGE);
    next_init();
    l2_init();
    frame_init();
    input_init();
    frame_hook = input_sample;              /* a tap shorter than a (slow) game frame still counts */
    input_latch(1);
    old = map(BANK_VIEW);
    render_palette();
    unmap(old);
    old = map(BANK_FRONT);
    front_init(font);
    unmap(old);
    zx_log("ap: ready\n");
    last = frame_ticks;
    for (;;) {
        uint8_t now = frame_ticks, ticks = (uint8_t)(now - last);
        last = now;
        /* a tick is 2 frames; a slow frame runs at most 8 (the game slows) */
        ticks += odd;
        odd = ticks & 1;
        ticks >>= 1;
        if (ticks > 8) ticks = 8;
        old = map(BANK_FRONT);
        front_frame(ticks);
        unmap(old);
        old = map(BANK_VIEW);
        render_view(&g, ap_probe.state == ST_FLY);   /* (the sight is for flying) */
        unmap(old);
        old = map(BANK_FRONT);
        front_draw();
        unmap(old);
        frame_wait();
        l2_flip();
    }
}
