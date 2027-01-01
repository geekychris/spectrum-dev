/*
 * front.c - the title (the autopilot racing behind it), the countdown, the
 * race's messages and HUD, the lives, game over and the high scores. In bank
 * 18 (main.c): the rules are reached through main.c's wrappers only.
 */
#include <stdint.h>
#include <arch/zxn.h>
#include "zxgame.h"
#include "nextgfx.h"
#include "nexttile.h"
#include "tmtext.h"
#include "zxlog.h"
#include "shell.h"

enum { SL_SCORE, SL_TRACK, SL_PLACE, SL_TIME, SL_GATE, SL_LIVES, SL_BOOST, SL_BIG, SL_MSG, SL_SUB,
       SL_T0, SL_T1, SL_T2, SL_T3, SL_T4, SL_COUNT };
enum { P_WHITE, P_YELLOW, P_CYAN, P_RED };

static const char *const track_names[RR_TRACKS] = {
    "GREEN VALLEY", "RED CANYON", "DUNE RUN", "FROST PASS", "BASALT GORGE", "SKY RIDGE"
};

static tmt_slot slots[SL_COUNT];
static uint8_t state, lives;
static uint16_t timer;                  /* ticks in this state */
static uint16_t msg_timer;
static char msg[32];
static hs_editor ed;
static int8_t rank;

static void set_state(uint8_t s)
{
    state = s;
    timer = 0;
    msg_timer = 0;
    msg[0] = 0;
    tmt_clear();
}

static void message(const char *s, uint16_t ticks)
{
    char *d = msg;
    while (*s && d < msg + sizeof(msg) - 1) *d++ = *s++;
    *d = 0;
    msg_timer = ticks;
}

static void title(void)
{
    autopilot = 0;
    rules_new(5, 1);
    set_state(ST_TITLE);
    zx_log("rr: title\n");
}

void front_init(const uint8_t *font)
{
    static const uint8_t blank[32];
    static const uint16_t pen[4] = { 0x1FF, 0x1F8, 0x03F, 0x1C0 };
    uint8_t i;
    tm_init();
    tm_def(0, blank, 1);
    for (i = 0; i < 96; i++) tm_glyphnx(1 + i, font + i * 8, 1, 1, 2, 1);   /* white kerbs pass behind */
    for (i = 0; i < 4; i++) {
        tm_pal(i, 1, pen[i]);
        tm_pal(i, 2, 0);                                    /* the big letters' shadow */
    }
    tm_clear();
    next_reg(0x15, (uint8_t)((next_reg_read(0x15) & ~0x1C) | 0x08));    /* sprites, tilemap, Layer 2 */
    tmt_init(slots, SL_COUNT, font, 1, 97);
    hs_init(500);
    title();
}

static void start_game(void)
{
    lives = LIVES;
    autopilot = 0;
    rules_new((uint32_t)frame_count | 1, 1);
    set_state(ST_COUNT);
    zx_log("rr: start lives=%u\n", lives);
}

static void game_over(void)
{
    set_state(ST_OVER);
    zx_log("rr: gameover score=%ld won=%ld\n", (long)g.score, (long)g.won);
}

static void lose_life(const char *why)
{
    lives--;
    zx_log("rr: life lost lives=%u why=%s score=%ld\n", lives, why, (long)g.score);
    if (!lives) { game_over(); return; }
    set_state(ST_LOST);
}

static void events(void)
{
    uint8_t i;
    static char why[8];
    for (i = 0; i < g.nev; i++) {
        const RREvent *e = &g.ev[i];
        switch ((uint8_t)e->type) {
        case RRE_GATE:
            message("GATE", 25);
            beep(120, 20);
            zx_log("rr: gate n=%ld score=%ld\n", (long)e->a + 1, (long)g.score);
            break;
        case RRE_MISS: message("MISSED A GATE", 40); zx_log("rr: miss n=%ld\n", (long)e->a + 1); break;
        case RRE_JUMP: message("AIR!", 25); break;
        case RRE_BUMP: beep_noise(20); break;
        case RRE_FINISH:
            zx_log("rr: finish place=%ld score=%ld\n", (long)e->a, (long)g.score);
            break;
        case RRE_QUALIFY: message("QUALIFIED", RR_BETWEEN); break;
        case RRE_FAIL: message("TOO SLOW TO QUALIFY", RR_BETWEEN); break;
        case RRE_TRACK:
            zx_log("rr: track=%ld\n", (long)g.track);
            message(track_names[g.track - 1], 60);
            break;
        case RRE_TIMEOUT: why[0] = 't'; break;
        }
    }
    g.nev = 0;
    if (g.over) {
        const char *w = why[0] ? "timeout" : "unqualified";
        why[0] = 0;
        lose_life(w);
    } else if (g.won) game_over();
}

static unsigned controls(uint8_t in)
{
    unsigned r = 0;
    if (in & IN_LEFT) r |= RR_IN_LEFT;
    if (in & IN_RIGHT) r |= RR_IN_RIGHT;
    if (in & IN_UP) r |= RR_IN_UP;
    if (in & IN_DOWN) r |= RR_IN_DOWN;
    if (in & IN_FIRE) r |= RR_IN_FIRE;
    return r;
}

static void tick(void)
{
    uint8_t held = input_read(), pressed;       /* once a tick: input_pressed goes by it */
    timer++;
    if (msg_timer && !--msg_timer) msg[0] = 0;
    pressed = input_pressed() & (IN_FIRE | IN_START);
    if ((state == ST_RACE || state == ST_COUNT) && input_letter_pressed() == 'B') {
        autopilot ^= 1;
        zx_log("rr: autopilot=%u\n", autopilot);
    }
    switch (state) {
    case ST_TITLE:
        rules_tick(rules_bot());
        g.nev = 0;
        if (g.over || g.won || g.finished) rules_new(5, 1);
        if (pressed && timer > 12) start_game();
        break;
    case ST_COUNT:
        if (timer % 25 == 1) beep(200, 30);
        if (timer >= 75) { set_state(ST_RACE); message("GO!", 25); zx_log("rr: go\n"); }
        break;
    case ST_RACE:
        rules_tick(autopilot ? rules_bot() : controls(held));
        events();
        break;
    case ST_LOST:
        if (timer >= 75) { rules_retry(); set_state(ST_COUNT); zx_log("rr: retry track=%ld\n", (long)g.track); }
        break;
    case ST_OVER:
        if (timer >= 100 || (pressed && timer > 25)) {
            rank = hs_rank((uint32_t)g.score);
            if (rank >= 0) {
                hs_edit_begin(&ed);
                set_state(ST_ENTRY);
                zx_log("rr: hiscore rank=%d\n", rank + 1);
            } else title();
        }
        break;
    case ST_ENTRY:
        if (hs_edit_step(&ed) & HS_EDIT_DONE) {
            hs_insert(rank, ed.name, (uint32_t)g.score);
            zx_log("rr: name=%s\n", ed.name);
            set_state(ST_TABLE);
        }
        break;
    default:
        if (timer >= 150 || (pressed && timer > 25)) title();
        break;
    }
}

void front_frame(uint8_t ticks)
{
    while (ticks--) tick();
    rr_probe.state = state;
    rr_probe.lives = lives;
    rr_probe.track = (uint8_t)g.track;
    rr_probe.autopilot = autopilot;
    rr_probe.gate = (uint8_t)g.gate;
    rr_probe.place = rules_place();
    rr_probe.won = (uint8_t)g.won;
    rr_probe.boosting = (uint8_t)g.boosting;
    rr_probe.score = g.score;
    rr_probe.z = g.z >> 16;
    rr_probe.ticks = g.tick;
}

static char *put(char *d, const char *s)
{
    while (*s) *d++ = *s++;
    *d = 0;
    return d;
}

static void label(uint8_t id, uint8_t col, uint8_t row, const char *s, int32_t v, uint8_t pal)
{
    char b[24], *d = put(b, s);
    tmt_num(d, v);
    tmt_say(id, col, row, b, pal, 1, 0);
}

static void hud(void)
{
    char b[24], *d;
    uint8_t n;
    label(SL_SCORE, 5, 4, "SCORE ", g.score, P_WHITE);
    label(SL_TRACK, 19, 4, "TRACK ", g.track, P_CYAN);
    label(SL_PLACE, 28, 4, "PLACE ", rr_probe.place, P_YELLOW);
    label(SL_TIME, 5, 5, "TIME ", (g.time_left + 24) / 25, g.time_left < 250 ? P_RED : P_WHITE);
    label(SL_GATE, 19, 5, "GATE ", g.gate, P_CYAN);
    label(SL_LIVES, 28, 5, "LIVES ", lives, P_YELLOW);
    d = put(b, autopilot ? "AUTOPILOT " : "BOOST ");
    /* a mark a tenth of the charge (0..100), counted down: never past b */
    for (n = (uint8_t)(g.energy >> 16); n >= 10 && d < b + sizeof(b) - 1; n -= 10) *d++ = '=';
    *d = 0;
    tmt_say(SL_BOOST, 5, 27, b, P_YELLOW, 1, 0);
}

static void table(void)
{
    uint8_t i;
    char b[24], *d;
    for (i = 0; i < HS_ENTRIES; i++) {
        d = put(b, hs_table[i].name);
        d = put(d, "  ");
        tmt_num(d, (int32_t)hs_table[i].score);
        tmt_say(SL_T0 + i, TMT_CENTRE, 14 + 2 * i, b, i == rank ? P_YELLOW : P_WHITE, 1, 0);
    }
}

void front_draw(void)
{
    char b[24];
    switch (state) {
    case ST_TITLE:
        tmt_say(SL_BIG, TMT_CENTRE, 8, "RIDGE RUNNER", P_YELLOW, 2, 1);
        tmt_say(SL_MSG, TMT_CENTRE, 22, "SPACE TO RACE", (timer & 16) ? P_WHITE : P_CYAN, 1, 0);
        tmt_say(SL_SUB, TMT_CENTRE, 24, "O P STEER  Q GO  A BRAKE", P_WHITE, 1, 0);
        tmt_say(SL_T0, TMT_CENTRE, 25, "SPACE BOOST  B AUTOPILOT", P_WHITE, 1, 0);
        return;
    case ST_COUNT:
        hud();
        tmt_say(SL_MSG, TMT_CENTRE, 11, track_names[g.track - 1], P_WHITE, 1, 0);
        b[0] = (char)('3' - (timer < 75 ? timer / 25 : 2));
        b[1] = 0;
        tmt_say(SL_BIG, TMT_CENTRE, 13, b, P_YELLOW, 3, 1);
        return;
    case ST_RACE:
        hud();
        if (msg[0]) tmt_say(SL_MSG, TMT_CENTRE, 9, msg, P_YELLOW, 1, 0);
        else tmt_quiet(SL_MSG);
        return;
    case ST_LOST:
        hud();
        tmt_say(SL_BIG, TMT_CENTRE, 11, "RACE LOST", P_RED, 2, 1);
        label(SL_MSG, 14, 15, "LIVES LEFT ", lives, P_WHITE);
        return;
    case ST_OVER:
        tmt_say(SL_BIG, TMT_CENTRE, 11, g.won ? "CHAMPION" : "GAME OVER", g.won ? P_YELLOW : P_RED, 2, 1);
        label(SL_MSG, 14, 15, "SCORE ", g.score, P_WHITE);
        return;
    case ST_ENTRY:
        tmt_say(SL_BIG, TMT_CENTRE, 9, "HIGH SCORE", P_YELLOW, 2, 1);
        tmt_say(SL_SUB, TMT_CENTRE, 13, "TYPE YOUR INITIALS", P_WHITE, 1, 0);
        tmt_say(SL_MSG, TMT_CENTRE, 16, ed.name, P_CYAN, 3, 1);
        return;
    default:
        tmt_say(SL_BIG, TMT_CENTRE, 9, "BEST RACERS", P_CYAN, 2, 1);
        table();
        return;
    }
}
