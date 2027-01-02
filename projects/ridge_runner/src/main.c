/*
 * Ridge Runner for the Spectrum Next - port of amiga_mcp/examples/ridge_runner.
 *
 * rr_core.c is the original's rules (25 ticks a second, tools/check_core.sh),
 * view.c its scene as polygons on Layer 2, drawn 96 rows high and doubled by
 * the copper; front.c the title, the HUD (tilemap), lives, game over and the
 * high scores. This file is the frame loop and the bank switching.
 *
 * Memory (Makefile BANKED, sdk/include/zxbank.h):
 *   0x0000-0x3FFF  bank 16 (pages 32, 33): rr_core.c, the rules;
 *                  bank 17 (pages 34, 35): view.c, while the scene is made;
 *                  bank 18 (pages 36, 37): front.c; the ROM otherwise
 *   0x4000-0x5FFF  bank 5: the tilemap (the ULA is off); page 40 while the
 *                  view runs (view.c's work arrays)
 *   0x6000-0x7FFF  Layer 2's pages while drawing (l2poly)
 *   0x8000-0xEFFF  this, rr_ground.c, the SDK, the game's and the view's variables
 *   0xF000-        the IM 2 table, the stack
 *   banks 9-14     Layer 2 (two 256 x 192 buffers)
 * Code in a bank only calls main memory.
 */
#include <stdint.h>
#include <string.h>
#include <arch/zxn.h>
#include "zxgame.h"
#include "zxbank.h"
#include "nextgfx.h"
#include "nextcopper.h"
#include "l2poly.h"
#include "zxlog.h"
#include "view.h"
#include "shell.h"

RRGame g;
Probe rr_probe;
uint8_t autopilot;

static int32_t cam_yaw;
static uint8_t shown_track;
static uint8_t font[768];

static uint16_t map(uint8_t bank) { uint16_t old = bank_mapped(); BANK_MAP(bank); return old; }
static void unmap(uint16_t old) { ZXN_WRITE_MMU0((uint8_t)(old >> 8)); ZXN_WRITE_MMU1((uint8_t)old); }

/* the view's code at 0x0000 and its work arrays at 0x4000 (view.h); page 10
   (bank 5, the tilemap) back after */
static uint16_t view_map(void) { uint16_t old = map(BANK_VIEW); ZXN_WRITE_MMU2(VIEW_PAGE); return old; }
static void view_unmap(uint16_t old) { ZXN_WRITE_MMU2(10); unmap(old); }

/* a track was loaded: its colours, the view's caches, the camera behind the bike */
static void new_track(void)
{
    uint16_t old = view_map();
    uint8_t i, theme = view_theme(g.track);
    for (i = 0; i < 33; i++) {
        uint16_t c = view_themes[theme][i];         /* 12-bit RGB -> 9-bit */
        pal_set(1, i, (uint16_t)(((c >> 9) & 7) << 6 | ((c >> 5) & 7) << 3 | ((c >> 1) & 7)));
    }
    view_new_track(&g);
    view_unmap(old);
    cam_yaw = g.yaw;
    shown_track = (uint8_t)g.track;
}

void rules_new(uint32_t seed, uint8_t track)
{
    uint16_t old = map(BANK_RULES);
    rr_new_game(&g, seed, track);
    unmap(old);
    new_track();
}

void rules_tick(unsigned in)
{
    uint16_t old = map(BANK_RULES);
    rr_tick(&g, in);
    unmap(old);
    if (g.track != shown_track) new_track();
    else cam_yaw = (cam_yaw + (int32_t)(int16_t)(g.yaw - cam_yaw) / 4) & 0xFFFF;
}

unsigned rules_bot(void)
{
    uint16_t old = map(BANK_RULES);
    unsigned in = rr_bot(&g);
    unmap(old);
    return in;
}

void rules_retry(void)
{
    uint16_t old = map(BANK_RULES);
    rr_load_track(&g, g.track);
    unmap(old);
    g.over = 0;
    g.between = 0;
    new_track();
}

uint8_t rules_place(void)
{
    uint16_t old = map(BANK_RULES);
    uint8_t p = (uint8_t)rr_place_now(&g);
    unmap(old);
    return p;
}

static void fill(const int16_t *xy, uint8_t n, uint8_t pen) { l2p_poly(xy, n, pen); }

static void scene(void)
{
    ViewIn in;
    uint16_t old = view_map();
    in.cam_yaw = cam_yaw;
    in.show_player = 1;
    view_build(&g, &in);
    l2p_begin();
    view_draw(fill);
    l2p_end();
    view_unmap(old);
}

/* Layer 2's row L / 2 on display line L: every other line its Y scroll steps back */
static void double_lines(void)
{
    uint8_t line;
    copper_begin();
    copper_move(0x17, 0);
    for (line = 1; line < 192; line += 2) {
        copper_wait(line - 1, 50);
        copper_move(0x17, (uint8_t)(192 - (line + 1) / 2));
    }
    copper_wait(191, 50);
    copper_move(0x17, 0);
    copper_end();
}

int main(void)
{
    uint8_t last, odd = 0;
    uint16_t old;
    memcpy(font, (const void *)0x3D00, sizeof(font));   /* the ROM font, while the ROM is there */
    next_init();
    l2_init();
    frame_init();
    input_init();
    frame_hook = input_sample;              /* a tap shorter than a (slow) game frame still counts */
    input_latch(1);
    l2p_top = 0;
    l2p_bot = VIEW_H;
    double_lines();
    old = map(BANK_FRONT);
    front_init(font);
    unmap(old);
    zx_log("rr: ready\n");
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
        scene();
        old = map(BANK_FRONT);
        front_draw();
        unmap(old);
        frame_wait();
        l2_flip();
    }
}
