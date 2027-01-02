// SPDX-License-Identifier: MIT
// Copyright (c) 2026 Chris Collins <chris@hitorro.com>

/*
 * ap_bot.c - the autopilot (bank 18).
 *
 * port: a part of the original's ap_core.c, its functions unchanged (split for banking; ap_tramp.c).
 */
/* called from other banks through ap_tramp.c, which has the plain names */
#define ap_bot ap_bot_b
#include <string.h>
#include "a3d.h"
#include "ap.h"
#include "ap_int.h"

/* ---------- the autopilot ---------- */
static int32_t nearest_ground(const APGame *g, int32_t objective_only)
{
    const Plane *p = &g->p[0];
    int k, best = -1;
    int32_t bd = 0x7FFFFFFF;
    for (k = 0; k < g->ngr; k++) {
        const Ground *o = &g->gr[k];
        int32_t d;
        if (!o->alive || (objective_only && !o->objective)) continue;
        d = a3_hypot((o->x - p->x) >> 16, (o->z - p->z) >> 16);
        if (d < bd) { bd = d; best = k; }
    }
    return best;
}

unsigned ap_bot(APGame *g)
{
    Plane *p = &g->p[0];
    unsigned in;
    int t, k;
    int32_t alt;
    if (p->state != PS_FLY) return 0;
    if (p->on_ground) return AP_IN_THR_UP | (p->v > V_LIFT + FX(0.1) ? AP_IN_NOSEUP : 0);
    alt = (p->y - ap_ground_y(p->x, p->z)) >> 16;
    if (g->bot_t > 0) g->bot_t--;
    if (g->bot_mode == 1 && g->bot_t > 0)    /* climbing away after a strafing run */
        return ap_steer(g, p, p->x + 400 * a3_sin(p->yaw), FROMI(280), p->z + 400 * a3_cos(p->yaw), 0);
    if (g->bot_mode == 1) g->bot_mode = 2;    /* then out, to come round again */
    /* aeroplanes first: whatever is near, or (defending) the bombers anywhere */
    t = nearest_foe(g, 0, g->mission == 5 ? 6000 : g->ngr ? 900 : 1500);
    if (g->phase == PH_OUT && g->mission == 3) {    /* escorting: whoever is near a Heron */
        int best = -1;
        int32_t bd = 1300;
        for (k = 1; k < g->np; k++) {
            const Plane *h = &g->p[k];
            int j;
            if (h->type != PT_HERON || h->state != PS_FLY) continue;
            for (j = 1; j < g->np; j++) {
                const Plane *e = &g->p[j];
                int32_t d;
                if (e->side != SIDE_ENEMY || e->state != PS_FLY) continue;
                d = (int32_t)(fhypot3(e->x - h->x, e->y - h->y, e->z - h->z) >> 16);
                if (d < bd) { bd = d; best = j; }
            }
        }
        if (best >= 0) t = best;
    }
    if ((g->mission == 5 || g->mission == 8) && g->phase == PH_OUT) {   /* the bombers, the ace: before the rest */
        int32_t obj = -1;
        for (k = 1; k < g->np; k++)
            if (g->p[k].state == PS_FLY && g->p[k].objective == 1) { obj = k; break; }
        t = nearest_foe(g, 0, 500);
        if (t >= 0 && g->p[t].objective == 2) t = -1;        /* leave the waiting wingmen be */
        if (t >= 0 && obj >= 0 && g->p[obj].type == PT_OX && off_nose(&g->p[t], p->x, p->y, p->z) > 3000) t = -1;
        if (t < 0) t = obj;             /* a fighter on your tail first, then the bombers */
    }
    if (t >= 0 && g->p[t].ai == AI_FLEE && g->p[t].objective == 0 && g->phase != PH_OUT) t = -1;
    for (k = 1; k < g->np; k++) {       /* anything about to hit you: up and away */
        const Plane *q = &g->p[k];
        if (q->state == PS_FLY && fabs_(q->x - p->x) < FX(45) && fabs_(q->z - p->z) < FX(45) && fabs_(q->y - p->y) < FX(25))
            return AP_IN_THR_UP | (q->y > p->y ? AP_IN_NOSEDN : AP_IN_NOSEUP) |
                   (sang(ap_angle_to(q->x - p->x, q->z - p->z) - p->yaw) > 0 ? AP_IN_LEFT : AP_IN_RIGHT);
    }
    if (t >= 0) {
        const Plane *q = &g->p[t];
        fix ax, ay, az;
        int32_t d = (int32_t)(fhypot3(q->x - p->x, q->y - p->y, q->z - p->z) >> 16);
        lead(p, q, &ax, &ay, &az);
        in = ap_steer(g, p, ax, ay, az, 1);
        if (d < 380 && off_nose(p, ax, ay, az) < 700 && p->heat < 80 && !p->jam) in |= AP_IN_FIRE;
        if ((d < 110 || (d < 260 && off_nose(q, p->x, p->y, p->z) < 3500)) && off_nose(p, q->x, q->y, q->z) < 5000) {
            /* don't ram it: under a head-on pass, or over the top of one ahead */
            int32_t under = d >= 110 || q->y > p->y;
            in = AP_IN_THR_UP | (in & AP_IN_FIRE) | (under ? AP_IN_NOSEDN : AP_IN_NOSEUP);
            if (d < 70) in &= ~AP_IN_FIRE;
        }
        return in;
    }
    if (g->phase == PH_OUT) {
        /* a ground target: line up from height, dive at it, fire, climb away */
        int32_t k2 = nearest_ground(g, 1);
        if (k2 < 0 && g->mission == 6) k2 = nearest_ground(g, 0);
        if (k2 >= 0 && g->gr[k2].type != GT_BALLOON)       /* the guns round it first */
            for (k = 0; k < g->ngr; k++) {
                const Ground *a = &g->gr[k];
                if (a->alive && a->type == GT_AA && !a->line &&
                    a3_hypot((a->x - g->gr[k2].x) >> 16, (a->z - g->gr[k2].z) >> 16) < 450 &&
                    a3_hypot((a->x - p->x) >> 16, (a->z - p->z) >> 16) <
                    a3_hypot((g->gr[k2].x - p->x) >> 16, (g->gr[k2].z - p->z) >> 16) + 200) { k2 = k; break; }
            }
        if (k2 >= 0) {
            const Ground *o = &g->gr[k2];
            fix cy = o->y + FROMI(gtype[o->type].cy), ox = o->x, oz = o->z;
            int32_t hd = a3_hypot((o->x - p->x) >> 16, (o->z - p->z) >> 16);
            int32_t aim_alt = (o->y >> 16) + 15;
            if (o->ds) {                /* moving: aim where it will be */
                int32_t ticks = (int32_t)(fhypot3(o->x - p->x, cy - p->y, o->z - p->z) / (p->v + AP_BULLET_V));
                fix s2 = o->s + o->ds * ticks;
                if (o->line == 1) { ox = s2; oz = FROMI(ap_rail_z(s2 >> 16)); }
                else ap_road_pos(s2, &ox, &oz);
            }
            if (o->type == GT_BALLOON) {
                in = ap_steer(g, p, o->x, cy, o->z, 1);
                if (hd < 420 && off_nose(p, o->x, cy, o->z) < 900 && p->heat < 85 && !p->jam) in |= AP_IN_FIRE;
                if (hd < 70) { g->bot_mode = 1; g->bot_t = 40; }
                return in;
            }
            {
                int32_t err = iabs(sang(ap_angle_to(o->x - p->x, o->z - p->z) - p->yaw));
                /* too close to line up: extend away, then turn in */
                if (g->bot_mode == 2 && hd < 900) return ap_steer(g, p, p->x - (o->x - p->x), FROMI(aim_alt + 260), p->z - (o->z - p->z), 0);
                g->bot_mode = 0;
                if (hd < 650 && err > 3500) { g->bot_mode = 2; return ap_steer(g, p, p->x - (o->x - p->x), FROMI(aim_alt + 260), p->z - (o->z - p->z), 0); }
                if (err > 2500 || hd > 850) return ap_steer(g, p, o->x, FROMI(hd > 1500 ? 330 : aim_alt + 260), o->z, 0);
            }
            in = ap_steer(g, p, ox, cy, oz, 1);
            if (hd < 450 && off_nose(p, ox, cy, oz) < 800 && p->heat < 85 && !p->jam) in |= AP_IN_FIRE;
            if (alt < 70 || hd < 90) { g->bot_mode = 1; g->bot_t = 45; }
            return in;
        }
        if (g->wp_next < g->nwp) {
            const Waypoint *w = &g->wp[g->wp_next];
            return ap_steer(g, p, w->x, FROMI(w->alt), w->z, 0);
        }
        if (g->mission == 3) {          /* keep with the Herons */
            for (k = 1; k < g->np; k++)
                if (g->p[k].type == PT_HERON && g->p[k].state == PS_FLY && !g->p[k].home) {
                    const Plane *h = &g->p[k];
                    return ap_steer(g, p, h->x - 200 * a3_sin(h->yaw), h->y + FROMI(60), h->z - 200 * a3_cos(h->yaw), 0);
                }
        }
        t = nearest_foe(g, 0, 9000);    /* nothing else to do: find a fight */
        if (t >= 0 && (g->p[t].objective || g->mission == 8)) return ap_steer(g, p, g->p[t].x, g->p[t].y, g->p[t].z, 0);
        if (g->mission == 5)            /* waiting for the bombers over the front */
            return ap_steer(g, p, FROMI(-200), FROMI(420), FROMI(1200), 0);
    }
    return ap_steer(g, p, FROMI(AP_HOME_X), FROMI(300), FROMI(AP_HOME_Z), 0);
}
