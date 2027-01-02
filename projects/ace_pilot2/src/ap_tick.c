// SPDX-License-Identifier: MIT
// Copyright (c) 2026 Chris Collins <chris@hitorro.com>

/*
 * ap_tick.c - the tick, the ground traffic, what the front end asks about the objective, and the state's hash (bank 23).
 *
 * port: a part of the original's ap_core.c, its functions unchanged (split for banking; ap_tramp.c).
 */
/* called from other banks through ap_tramp.c, which has the plain names */
#define ap_tick ap_tick_b
#define move_ground move_ground_b
#define ap_objective_pos ap_objective_pos_b
#define ap_objective_text ap_objective_text_b
#define ap_state_hash ap_state_hash_b
#include <string.h>
#include "a3d.h"
#include "ap.h"
#include "ap_int.h"

int32_t ap_objective_pos(const APGame *g, fix *x, fix *z)
{
    const Plane *p = &g->p[0];
    int k, best = -1;
    int32_t bd = 0x7FFFFFFF;
    if (g->phase == PH_HOME) { *x = FROMI(AP_HOME_X); *z = FROMI(AP_HOME_Z); return 1; }
    if (g->phase != PH_OUT) return 0;
    if (g->wp_next < g->nwp) { *x = g->wp[g->wp_next].x; *z = g->wp[g->wp_next].z; return 1; }
    for (k = 0; k < g->ngr; k++)
        if (g->gr[k].alive && g->gr[k].objective) {
            int32_t d = a3_hypot((g->gr[k].x - p->x) >> 16, (g->gr[k].z - p->z) >> 16);
            if (d < bd) { bd = d; best = k; }
        }
    if (best >= 0) { *x = g->gr[best].x; *z = g->gr[best].z; return 1; }
    for (k = 1; k < g->np; k++) {
        const Plane *q = &g->p[k];
        if (q->state == PS_FLY && (q->objective == 1 || (g->mission == 3 && q->type == PT_HERON && !q->home))) {
            int32_t d = a3_hypot((q->x - p->x) >> 16, (q->z - p->z) >> 16);
            if (d < bd) { bd = d; best = k; }
        }
    }
    if (best >= 0) { *x = g->p[best].x; *z = g->p[best].z; return 1; }
    return 0;
}

static void put_num(char *b, int32_t n)
{
    char t[12];
    int k = 0, j = 0;
    if (n < 0) { b[j++] = '-'; n = -n; }
    do { t[k++] = (char)('0' + n % 10); n /= 10; } while (n && k < 11);
    while (k) b[j++] = t[--k];
    b[j] = 0;
}

void ap_objective_text(const APGame *g, char *buf)
{
    char n1[12], n2[12];
    buf[0] = 0;
    switch (g->phase) {
    case PH_HOME: strcpy(buf, "RETURN TO LARKSPUR FIELD"); return;
    case PH_DONE: strcpy(buf, "MISSION COMPLETE"); return;
    case PH_FAILED: strcpy(buf, "MISSION FAILED"); return;
    }
    if (g->wp_next < g->nwp) {
        put_num(n1, g->wp_next + 1); put_num(n2, g->nwp);
        strcpy(buf, "PATROL MARKER "); strcat(buf, n1); strcat(buf, " OF "); strcat(buf, n2);
        return;
    }
    put_num(n1, g->done); put_num(n2, g->need);
    switch (g->mission) {
    case 2: strcpy(buf, "BALLOONS "); break;
    case 3: strcpy(buf, "ESCORT THE HERONS"); return;
    case 4: strcpy(buf, "TRAIN "); break;
    case 5: strcpy(buf, "BOMBERS "); break;
    case 6: strcpy(buf, "SUPPLY DUMPS "); break;
    case 7: strcpy(buf, "HANGARS "); break;
    case 8: strcpy(buf, "THE GREY FALCON"); return;
    default: strcpy(buf, "TARGETS "); break;
    }
    strcat(buf, n1); strcat(buf, "/"); strcat(buf, n2);
}

uint32_t ap_state_hash(const APGame *g)
{
    uint32_t h = 2166136261UL;
    int i, j;
#define MIX(v) do { h ^= (uint32_t)(v); h *= 16777619UL; } while (0)
    for (i = 0; i < g->np; i++) {
        const Plane *p = &g->p[i];
        const int32_t v[] = { p->type, p->state, p->hp, p->x, p->y, p->z, p->v, p->yaw, p->pitch, p->roll,
                              p->throttle, p->heat, p->ammo, p->ai, p->on_ground };
        for (j = 0; j < 15; j++) MIX(v[j]);
    }
    for (i = 0; i < g->ngr; i++) { MIX(g->gr[i].alive); MIX(g->gr[i].hp); MIX(g->gr[i].x); MIX(g->gr[i].z); }
    for (i = 0; i < AP_MAX_BULLETS; i++) if (g->b[i].alive) { MIX(g->b[i].x); MIX(g->b[i].y); MIX(g->b[i].z); }
    {
        const int32_t v[] = { g->score, g->mission, g->phase, g->tick, g->mtick, g->kills, g->gkills, g->shots,
                              g->hits, g->lives, g->over, g->won, g->done, g->lost, (int32_t)g->rng };
        for (i = 0; i < 15; i++) MIX(v[i]);
    }
#undef MIX
    return h;
}

void move_ground(APGame *g)
{
    int k;
    for (k = 0; k < g->ngr; k++) {
        Ground *o = &g->gr[k];
        if (!o->alive || !o->ds) continue;
        o->s += o->ds;
        if (o->line == 1) {
            int32_t x = o->s >> 16;
            o->x = o->s;
            o->z = FROMI(ap_rail_z(x));
            o->yaw = ap_angle_to(FROMI(8), FROMI(ap_rail_z(x + 8) - ap_rail_z(x)));
        } else if (o->line == 2) {
            if (o->s > AP_ROAD_LEN || o->s < 0) { o->ds = -o->ds; o->s += 2 * o->ds; }
            ap_road_pos(o->s, &o->x, &o->z);
            o->yaw = o->ds > 0 ? ap_angle_to(FROMI(1300), -FROMI(1900)) : ap_angle_to(-FROMI(1300), FROMI(1900));
        }
    }
}

void ap_tick(APGame *g, unsigned in)
{
    Plane *p = &g->p[0];
    int k;
    if (g->over || g->won) return;
    g->tick++;
    g->mtick++;
    if (g->end_t > 0) g->end_t--;
    if (g->phase >= PH_DONE) in &= ~AP_IN_FIRE;
    /* you */
    if (p->state != PS_DEAD) {
        ap_fly(g, p, p->state == PS_FLY ? in : 0);
        guns(g, 0, (in & AP_IN_FIRE) != 0);
        if (p->on_ground && ap_on_runway(p->x, p->z) && p->v < FX(0.2) && p->state == PS_FLY) {
            if (++p->ground_t == 50) {
                p->ammo = AP_AMMO; p->hp = AP_HP; p->heat = 0; p->jam = 0;
                event(g, APE_REARMED, 0, 0, p->x, p->y, p->z);
            }
        } else p->ground_t = 0;
    }
    if (p->hit_t < 999) p->hit_t++;
    /* everyone else */
    for (k = 1; k < g->np; k++) {
        Plane *q = &g->p[k];
        unsigned qi = 0;
        if (q->state == PS_DEAD) continue;
        if (q->hit_t < 999) q->hit_t++;
        if (q->state == PS_FLY) {
            if (q->held) { held_fly(q); continue; }
            qi = q->ai == AI_ROUTE ? route_flyer(g, k) : fighter(g, k);
            if (ptype[q->type].rear) rear_gun(g, k);
        }
        ap_fly(g, q, qi);
        guns(g, k, (qi & AP_IN_FIRE) != 0);
    }
    /* collisions between aeroplanes */
    for (k = 1; k < g->np; k++) {
        Plane *q = &g->p[k];
        if (q->state != PS_FLY || p->state != PS_FLY) continue;
        if (fabs_(q->x - p->x) < FX(8) && fabs_(q->y - p->y) < FX(4) && fabs_(q->z - p->z) < FX(8) && q->hit_t > 10) {
            plane_hit(g, k, 0, 12);       /* a glancing blow: a real one would end you both */
            plane_hit(g, 0, k, 12);
        }
    }
    bullets(g);
    flak(g);
    move_ground(g);
    if (p->state != PS_FLY && g->phase < PH_DONE) {   /* shot down, or into the ground */
        g->phase = PH_FAILED; g->end_t = AP_END_TICKS;
        event(g, APE_FAILED, 0, 0, p->x, p->y, p->z);
    }
    mission_update(g);
}
