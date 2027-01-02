/*
 * front.c - the title (the autopilot flying behind it), the briefings, the
 * flight's HUD and messages, the lives, the debriefing and the high scores.
 * In bank 22 (main.c).
 */
#include <stdint.h>
#include <input.h>
#include <arch/zxn.h>
#include "zxgame.h"
#include "nextgfx.h"
#include "nexttile.h"
#include "tmtext.h"
#include "zxlog.h"
#include "shell.h"

enum { SL_0, SL_1, SL_2, SL_3, SL_4, SL_5, SL_6, SL_7, SL_BIG, SL_MSG, SL_SUB, SL_COUNT };
enum { P_WHITE, P_YELLOW, P_CYAN, P_RED };

static tmt_slot slots[SL_COUNT];
static uint8_t state;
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

static char *put(char *d, const char *s)
{
    while (*s) *d++ = *s++;
    *d = 0;
    return d;
}

static void message(const char *s, uint16_t ticks)
{
    put(msg, s);
    msg_timer = ticks;
}

static void title(void)
{
    autopilot = 0;
    ap_new_game(&g, 1, title_mission);
    set_state(ST_TITLE);
    zx_log("ap: title\n");
}

static void briefing(void)
{
    set_state(ST_BRIEF);
    zx_log("ap: brief mission=%u lives=%u\n", (uint8_t)g.mission, (uint8_t)g.lives);
}

void front_init(const uint8_t *font)
{
    static const uint8_t blank[32];
    static const uint16_t pen[4] = { 0x1FF, 0x1F8, 0x03F, 0x1C0 };
    uint8_t i;
    tm_init();
    tm_def(0, blank, 1);
    for (i = 0; i < 96; i++) tm_glyphnx(1 + i, font + i * 8, 1, 1, 2, 1);
    for (i = 0; i < 4; i++) {
        tm_pal(i, 1, pen[i]);
        tm_pal(i, 2, 0);
    }
    tm_clear();
    next_reg(0x15, (uint8_t)((next_reg_read(0x15) & ~0x1C) | 0x08));    /* sprites, tilemap, Layer 2 */
    tmt_init(slots, SL_COUNT, font, 1, 97);
    hs_init(100);
    title();
}

static void events(void)
{
    uint8_t i;
    for (i = 0; i < (uint8_t)g.nev; i++) {
        const APEvent *e = &g.ev[i];
        switch ((uint8_t)e->type) {
        case APE_FIRE: break;
        case APE_KILL:
            message("ENEMY DOWN", 40);
            zx_log("ap: kill score=%ld\n", (long)g.score);
            break;
        case APE_GKILL:
            message("TARGET DESTROYED", 40);
            zx_log("ap: gkill score=%ld\n", (long)g.score);
            break;
        case APE_JAM: message("GUNS JAMMED", 60); break;
        case APE_STALL: message("STALL", 25); break;
        case APE_EDGE: message("TURN BACK", 40); break;
        case APE_WAYPOINT:
            message("MARKER", 40);
            zx_log("ap: marker n=%ld score=%ld\n", (long)e->a, (long)g.score);
            break;
        case APE_OBJECTIVE: message("OBJECTIVE", 40); break;
        case APE_HOMEWARD: message("RETURN TO BASE", 75); zx_log("ap: homeward\n"); break;
        case APE_CRASH: if (!e->a) zx_log("ap: crash\n"); break;
        case APE_DOWN: message("YOU ARE HIT BADLY", 60); zx_log("ap: shot down\n"); break;
        case APE_DONE: zx_log("ap: done mission=%ld score=%ld\n", (long)e->a, (long)g.score); break;
        case APE_FAILED: message("MISSION FAILED", 75); zx_log("ap: failed why=%ld\n", (long)e->a); break;
        }
    }
    g.nev = 0;
}

static unsigned controls(uint8_t held)
{
    unsigned r = 0;
    if (held & IN_LEFT) r |= AP_IN_LEFT;
    if (held & IN_RIGHT) r |= AP_IN_RIGHT;
    if (held & IN_UP) r |= AP_IN_NOSEDN;           /* stick forward */
    if (held & IN_DOWN) r |= AP_IN_NOSEUP;         /* stick back */
    if (held & IN_FIRE) r |= AP_IN_FIRE;
    if (key_down(IN_KEY_SCANCODE_w)) r |= AP_IN_THR_UP;
    if (key_down(IN_KEY_SCANCODE_s)) r |= AP_IN_THR_DN;
    return r;
}

static void debrief(void)
{
    uint8_t before = (uint8_t)g.lives;
    if (ap_next(&g)) {
        if ((uint8_t)g.lives < before) zx_log("ap: life lost lives=%u score=%ld\n", (uint8_t)g.lives, (long)g.score);
        briefing();
        return;
    }
    if ((uint8_t)g.lives < before) zx_log("ap: life lost lives=0 score=%ld\n", (long)g.score);
    set_state(ST_OVER);
    zx_log("ap: gameover score=%ld won=%u\n", (long)g.score, (uint8_t)g.won);
}

static void tick(void)
{
    uint8_t held = input_read(), pressed;       /* once a tick: input_pressed goes by it */
    timer++;
    if (msg_timer && !--msg_timer) msg[0] = 0;
    pressed = input_pressed() & (IN_FIRE | IN_START);
    if ((state == ST_BRIEF || state == ST_FLY) && input_letter_pressed() == 'B') {
        autopilot ^= 1;
        zx_log("ap: autopilot=%u\n", autopilot);
    }
    switch (state) {
    case ST_TITLE:
        ap_tick(&g, ap_bot(&g));
        g.nev = 0;
        /* test.py: the Next flies the same war as the host (tools/trace.c) */
        if (!(g.tick % 100)) zx_log("ap: trace tick=%ld hash=%08lX\n", (long)g.tick, (unsigned long)ap_state_hash(&g));
        if (g.phase >= PH_DONE || g.over || g.mission != title_mission) ap_new_game(&g, 1, title_mission);
        if (pressed && timer > 12) {
            ap_new_game(&g, (uint32_t)frame_count | 1, 1);
            zx_log("ap: start lives=%u\n", (uint8_t)g.lives);
            briefing();
        }
        break;
    case ST_BRIEF:
        /* the autopilot reads it and goes */
        if ((pressed && timer > 12) || (autopilot && timer > 50)) {
            set_state(ST_FLY);
            zx_log("ap: take off mission=%u\n", (uint8_t)g.mission);
        }
        break;
    case ST_FLY:
        ap_tick(&g, autopilot ? ap_bot(&g) : controls(held));
        events();
        if (g.phase >= PH_DONE && g.end_t == 0) {
            set_state(ST_DEBRIEF);
        }
        break;
    case ST_DEBRIEF:
        if (timer >= 75 || (pressed && timer > 25)) debrief();
        break;
    case ST_OVER:
        if (timer >= 100 || (pressed && timer > 25)) {
            rank = hs_rank((uint32_t)g.score);
            if (rank >= 0) {
                hs_edit_begin(&ed);
                set_state(ST_ENTRY);
                zx_log("ap: hiscore rank=%d\n", rank + 1);
            } else title();
        }
        break;
    case ST_ENTRY:
        if (hs_edit_step(&ed) & HS_EDIT_DONE) {
            hs_insert(rank, ed.name, (uint32_t)g.score);
            zx_log("ap: name=%s\n", ed.name);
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
    ap_probe.state = state;
    ap_probe.lives = (uint8_t)g.lives;
    ap_probe.mission = (uint8_t)g.mission;
    ap_probe.autopilot = autopilot;
    ap_probe.phase = (uint8_t)g.phase;
    ap_probe.hp = (uint8_t)g.p[0].hp;
    ap_probe.won = (uint8_t)g.won;
    ap_probe.over = (uint8_t)g.over;
    ap_probe.score = g.score;
    ap_probe.tick = g.tick;
    ap_probe.alt = g.p[0].y >> 16;
}

static void label(uint8_t id, uint8_t col, uint8_t row, const char *s, int32_t v, uint8_t pal)
{
    static char b[24];
    tmt_num(put(b, s), v);
    tmt_say(id, col, row, b, pal, 1, 0);
}

static void hud(void)
{
    static char objective[40];
    const Plane *me = &g.p[0];
    label(SL_0, 5, 4, "SCORE ", g.score, P_WHITE);
    label(SL_1, 18, 4, "MISSION ", g.mission, P_CYAN);
    label(SL_2, 28, 4, "LIVES ", g.lives, P_YELLOW);
    ap_objective_text(&g, objective);
    tmt_say(SL_3, 5, 5, objective, P_YELLOW, 1, 0);
    label(SL_4, 5, 26, "SPEED ", me->v >> 12, P_WHITE);
    label(SL_5, 20, 26, "ALT ", me->y >> 16, P_WHITE);
    label(SL_6, 5, 27, "DAMAGE ", me->maxhp - me->hp, me->hp < 10 ? P_RED : P_WHITE);
    label(SL_7, 20, 27, me->jam ? "JAMMED " : "AMMO ", me->ammo, me->jam ? P_RED : P_WHITE);
    if (autopilot) tmt_say(SL_SUB, 28, 26, "AUTO", P_CYAN, 1, 0);
    else tmt_quiet(SL_SUB);
}

void front_draw(void)
{
    static char b[24];
    uint8_t i;
    switch (state) {
    case ST_TITLE:
        tmt_say(SL_BIG, TMT_CENTRE, 8, "ACE PILOT 2", P_YELLOW, 2, 1);
        tmt_say(SL_0, TMT_CENTRE, 20, "SPACE TO FLY", (timer & 16) ? P_WHITE : P_CYAN, 1, 0);
        tmt_say(SL_1, TMT_CENTRE, 23, "O P BANK  Q DIVE  A CLIMB", P_WHITE, 1, 0);
        tmt_say(SL_2, TMT_CENTRE, 24, "SPACE FIRE  W S THROTTLE", P_WHITE, 1, 0);
        tmt_say(SL_3, TMT_CENTRE, 25, "B AUTOPILOT", P_WHITE, 1, 0);
        return;
    case ST_BRIEF: {
        const APMission *m = &ap_missions[g.mission - 1];
        tmt_say(SL_BIG, TMT_CENTRE, 6, m->name, P_YELLOW, 2, 1);
        tmt_say(SL_MSG, TMT_CENTRE, 9, m->place, P_CYAN, 1, 0);
        for (i = 0; i < 4; i++) tmt_say(SL_0 + i, TMT_CENTRE, 13 + 2 * i, m->brief[i], P_WHITE, 1, 0);
        label(SL_4, 16, 22, "LIVES ", g.lives, P_YELLOW);
        tmt_say(SL_SUB, TMT_CENTRE, 25, "SPACE TO TAKE OFF", P_WHITE, 1, 0);
        return;
    }
    case ST_FLY:
        hud();
        if (msg[0]) tmt_say(SL_MSG, TMT_CENTRE, 8, msg, P_YELLOW, 1, 0);
        else tmt_quiet(SL_MSG);
        return;
    case ST_DEBRIEF:
        tmt_say(SL_BIG, TMT_CENTRE, 10, g.phase == PH_DONE ? "WELL DONE" : "MISSION FAILED",
                g.phase == PH_DONE ? P_YELLOW : P_RED, 2, 1);
        label(SL_MSG, 15, 15, "SCORE ", g.score, P_WHITE);
        return;
    case ST_OVER:
        tmt_say(SL_BIG, TMT_CENTRE, 10, g.won ? "VICTORY" : "GAME OVER", g.won ? P_YELLOW : P_RED, 2, 1);
        label(SL_MSG, 15, 15, "SCORE ", g.score, P_WHITE);
        tmt_say(SL_SUB, TMT_CENTRE, 18, ap_ranks[ap_rank(g.score)], P_CYAN, 1, 0);
        return;
    case ST_ENTRY:
        tmt_say(SL_BIG, TMT_CENTRE, 9, "HIGH SCORE", P_YELLOW, 2, 1);
        tmt_say(SL_SUB, TMT_CENTRE, 13, "TYPE YOUR INITIALS", P_WHITE, 1, 0);
        tmt_say(SL_MSG, TMT_CENTRE, 16, ed.name, P_CYAN, 3, 1);
        return;
    default:
        tmt_say(SL_BIG, TMT_CENTRE, 8, "ROLL OF HONOUR", P_CYAN, 2, 1);
        for (i = 0; i < HS_ENTRIES; i++) {
            char *d = put(put(b, hs_table[i].name), "  ");
            tmt_num(d, (int32_t)hs_table[i].score);
            tmt_say(SL_0 + i, TMT_CENTRE, 14 + 2 * i, b, i == rank ? P_YELLOW : P_WHITE, 1, 0);
        }
        return;
    }
}
