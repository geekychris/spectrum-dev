// SPDX-License-Identifier: MIT
// Copyright (c) 2026 Chris Collins <chris@hitorro.com>

/*
 * ap_pilot.c - steering and the computer's pilots (bank 17).
 *
 * port: a part of the original's ap_core.c, its functions unchanged (split for banking; ap_tramp.c).
 */
/* called from other banks through ap_tramp.c, which has the plain names */
#define ap_steer ap_steer_b
#define lead lead_b
#define off_nose off_nose_b
#define nearest_foe nearest_foe_b
#define rear_gun rear_gun_b
#define fighter fighter_b
#define route_flyer route_flyer_b
#define held_fly held_fly_b
#include <string.h>
#include "a3d.h"
#include "ap.h"
#include "ap_int.h"

/* ---------- steering: the computer's pilots and the autopilot ---------- */
unsigned ap_steer(const APGame *g, const Plane *p, fix tx, fix ty, fix tz, int32_t hard)
{
    fix dx = tx - p->x, dy = ty - p->y, dz = tz - p->z, hd = fhypot(dx, dz);
    int32_t dyaw = sang(ap_angle_to(dx, dz) - p->yaw);
    int32_t want_pitch = sang(ap_atan2(dy >> 4, hd >> 4));
    int32_t lim = hard ? 6400 : 4500, want_roll, bank = hard ? AP_BANK_MAX : 10000;
    int32_t alt = (p->y - ap_ground_y(p->x, p->z)) >> 16;
    unsigned in = AP_IN_THR_UP;
    (void)g;
    if (want_pitch > lim) want_pitch = lim;
    if (want_pitch < -lim) want_pitch = -lim;
    want_roll = dyaw * 4;
    if (want_roll > bank) want_roll = bank;
    if (want_roll < -bank) want_roll = -bank;
    /* the ground first */
    if (alt < 130 && want_pitch < 1800) want_pitch = 1800;
    if (alt < 70) { want_pitch = 3500; if (want_roll > 4000) want_roll = 4000; if (want_roll < -4000) want_roll = -4000; }
    if (p->v < AP_V_STALL + FX(0.5) && want_pitch > 0) want_pitch = 0;   /* too slow to climb */
    if (want_roll > p->roll + 350) in |= AP_IN_RIGHT;
    else if (want_roll < p->roll - 350) in |= AP_IN_LEFT;
    else if (want_roll > 1500 && (g->tick & 1)) in |= AP_IN_RIGHT;   /* hold the bank against its easing off */
    else if (want_roll < -1500 && (g->tick & 1)) in |= AP_IN_LEFT;
    if (iabs(dyaw) > 2500 && iabs(p->roll) > 4000 && sang(want_pitch - p->pitch) > -1500 && alt > 70) in |= AP_IN_NOSEUP;
    else if (sang(want_pitch - p->pitch) > 250) in |= AP_IN_NOSEUP;
    else if (sang(want_pitch - p->pitch) < -250) in |= AP_IN_NOSEDN;
    return in;
}

/* the point to aim at for a burst to meet the target */
void lead(const Plane *p, const Plane *t, fix *ax, fix *ay, fix *az)
{
    fix d = fhypot3(t->x - p->x, t->y - p->y, t->z - p->z);
    int32_t ticks = (int32_t)(d / (p->v + AP_BULLET_V));
    fix h = FMUL(t->v, a3_cos(t->pitch));
    if (ticks > 40) ticks = 40;
    *ax = t->x + FMUL(h, a3_sin(t->yaw)) * ticks;
    *ay = t->y + FMUL(t->v, a3_sin(t->pitch)) * ticks;
    *az = t->z + FMUL(h, a3_cos(t->yaw)) * ticks;
}

/* how far off the nose a point is: the larger of the yaw and pitch errors */
int32_t off_nose(const Plane *p, fix x, fix y, fix z)
{
    fix dx = x - p->x, dy = y - p->y, dz = z - p->z;
    int32_t ey = iabs(sang(ap_angle_to(dx, dz) - p->yaw));
    int32_t ep = iabs(sang(ap_atan2(dy >> 4, fhypot(dx, dz) >> 4) - p->pitch));
    return ey > ep ? ey : ep;
}

int32_t nearest_foe(const APGame *g, int32_t idx, int32_t range)
{
    const Plane *p = &g->p[idx];
    int k, best = -1;
    int32_t bd = range;
    for (k = 0; k < g->np; k++) {
        const Plane *t = &g->p[k];
        int32_t d;
        if (k == idx || t->state != PS_FLY || t->side == p->side) continue;
        d = (int32_t)(fhypot3(t->x - p->x, t->y - p->y, t->z - p->z) >> 16);
        if (t->type == PT_HERON) d -= 300;      /* the escorted are the prize */
        if (d < bd) { bd = d; best = k; }
    }
    return best;
}

void rear_gun(APGame *g, int32_t idx)
{
    Plane *p = &g->p[idx];
    int t;
    if (p->rear_cd > 0) { p->rear_cd--; return; }
    t = nearest_foe(g, idx, 260);
    if (t < 0 || off_nose(p, g->p[t].x, g->p[t].y, g->p[t].z) < 4500) return;   /* the gunner can't fire through the propeller */
    {
        const Plane *q = &g->p[t];
        fix ax, ay, az, dx, dy, dz;
        int32_t sc = ptype[p->type].scatter, yaw, pitch;
        lead(p, q, &ax, &ay, &az);
        dx = ax - p->x; dy = ay - p->y; dz = az - p->z;
        sc += sc / 2;                   /* from a swaying cockpit */
        yaw = ap_angle_to(dx, dz) + (int32_t)(ap_rand(g) % (uint32_t)(2 * sc)) - sc;
        pitch = sang(ap_atan2(dy >> 4, fhypot(dx, dz) >> 4)) + (int32_t)(ap_rand(g) % (uint32_t)(2 * sc)) - sc;
        spawn_bullet(g, idx, p->x, p->y + FX(3), p->z, yaw, pitch, AP_BULLET_V);
        p->rear_cd = 11;
    }
}

unsigned fighter(APGame *g, int32_t idx)
{
    Plane *p = &g->p[idx];
    unsigned in = 0;
    int32_t alt = (p->y - ap_ground_y(p->x, p->z)) >> 16;
    if (p->ai_t > 0) p->ai_t--;
    if (p->hp <= p->maxhp / 4 && p->type != PT_FALCON && p->ai != AI_FLEE) {
        p->ai = AI_FLEE;
        p->tx = p->x; p->tz = FROMI(AP_WORLD - 400);
    }
    if (alt < 110 && p->ai != AI_CLIMB && p->ai != AI_FLEE) { p->ai = AI_CLIMB; p->ai_t = 40; }
    switch (p->ai) {
    case AI_CLIMB:
        in = ap_steer(g, p, p->x + 200 * a3_sin(p->yaw), p->y + FROMI(150), p->z + 200 * a3_cos(p->yaw), 0);
        if (p->ai_t == 0 && alt > 200) p->ai = AI_PATROL;
        break;
    case AI_FLEE:
        in = ap_steer(g, p, p->tx, FROMI(200), p->tz, 0);
        break;
    case AI_BREAK:
        in = AP_IN_THR_UP | AP_IN_NOSEUP | (p->wp ? AP_IN_RIGHT : AP_IN_LEFT);
        if (p->ai_t == 0) p->ai = AI_PURSUE;
        break;
    case AI_PURSUE: {
        const Plane *t = p->target >= 0 ? &g->p[p->target] : NULL;
        fix ax, ay, az;
        int32_t d;
        if (!t || t->state != PS_FLY || (g->tick + idx) % 25 == 0) {
            p->target = nearest_foe(g, idx, 3200);
            if (p->target < 0) { p->ai = AI_PATROL; break; }
            t = &g->p[p->target];
        }
        d = (int32_t)(fhypot3(t->x - p->x, t->y - p->y, t->z - p->z) >> 16);
        lead(p, t, &ax, &ay, &az);
        in = ap_steer(g, p, ax, ay, az, 1);
        if (d < 360 && off_nose(p, ax, ay, az) < 950 && p->rest == 0) {
            in |= AP_IN_FIRE;
            if (++p->burst > 14) { p->burst = 0; p->rest = 22; }
        }
        if (p->rest > 0) p->rest--;
        if (d < 90 || (d < 240 && off_nose(t, p->x, p->y, p->z) < 3500 && off_nose(p, t->x, t->y, t->z) < 3500)) {
            /* too close, or head on: break away, climbing over (the player dives under) */
            p->ai = AI_BREAK; p->ai_t = 20;
            p->wp = sang(ap_angle_to(t->x - p->x, t->z - p->z) - p->yaw) < 0;   /* away from it */
        }
        /* someone on its tail: break, now and then */
        else if (d < 330 && off_nose(t, p->x, p->y, p->z) < 2000 && ap_rand(g) % 50 == 0) {
            p->ai = AI_BREAK; p->ai_t = 25 + (int32_t)(ap_rand(g) % 25); p->wp = (int32_t)(ap_rand(g) & 1);
        }
        break;
    }
    default:                            /* patrol: circle the post, look for a fight */
        if (p->objective == 2) {        /* the ace's wingmen watch, until he is hurt */
            int32_t k, waiting = 0;
            for (k = 1; k < g->np; k++)
                if (g->p[k].type == PT_FALCON && g->p[k].state == PS_FLY && g->p[k].hp * 3 > g->p[k].maxhp * 2) waiting = 1;
            if (waiting) {
                p->tx = g->p[0].x; p->tz = g->p[0].z;
                in = ap_steer(g, p, p->x + 300 * a3_sin(p->yaw + 9000), FROMI(p->talt), p->z + 300 * a3_cos(p->yaw + 9000), 0);
                break;
            }
            p->objective = 0;
        }
        if ((g->tick + idx) % 10 == 0) {
            int32_t t = nearest_foe(g, idx, 1800);
            if (t >= 0) { p->ai = AI_PURSUE; p->target = t; break; }
        }
        {
            int32_t dx = (p->tx - p->x) >> 16, dz = (p->tz - p->z) >> 16;
            if (a3_hypot(dx, dz) > 500) in = ap_steer(g, p, p->tx, FROMI(p->talt), p->tz, 0);
            else in = ap_steer(g, p, p->x + 300 * a3_sin(p->yaw + 9000), FROMI(p->talt), p->z + 300 * a3_cos(p->yaw + 9000), 0);
        }
        break;
    }
    if (p->ai != AI_PURSUE) p->burst = 0;
    return in;
}

/* the escorted two-seaters and the bombers: along the route */
unsigned route_flyer(APGame *g, int32_t idx)
{
    Plane *p = &g->p[idx];
    if (p->home) return ap_steer(g, p, p->tx, FROMI(p->talt), p->tz, 0);
    if (p->type == PT_HERON) {
        if (p->wp < g->nroute) {
            const Waypoint *w = &g->route[p->wp];
            int32_t d = a3_hypot((w->x - p->x) >> 16, (w->z - p->z) >> 16);
            if (d < 220) {
                p->wp++;
                if (p->wp == g->nroute) { p->ai_t = g->loiter; event(g, APE_ARRIVE, idx, p->type, p->x, p->y, p->z); }
            }
            return ap_steer(g, p, w->x, FROMI(w->alt), w->z, 0);
        }
        if (p->ai_t > 0) {              /* photographing: a wide circle over it */
            p->ai_t--;
            return ap_steer(g, p, p->x + 300 * a3_sin(p->yaw + 7000), FROMI(320), p->z + 300 * a3_cos(p->yaw + 7000), 0);
        }
        if (home_dist(p->x, p->z) < AP_HOME_R) {
            p->home = 1;
            p->tx = p->x; p->tz = p->z - FROMI(2000);
            event(g, APE_ARRIVE, idx, p->type, p->x, p->y, p->z);
        }
        return ap_steer(g, p, FROMI(AP_HOME_X), FROMI(300), FROMI(AP_HOME_Z), 0);
    }
    /* the bomber: to the target, the bombs, then away north */
    {
        int32_t d = a3_hypot((p->tx - p->x) >> 16, (p->tz - p->z) >> 16);
        if (d < 120) {
            g->lost++;
            event(g, APE_BOMBS, idx, p->type, p->x, p->y, p->z);
            p->home = 1;
            if (p->objective) g->need--;    /* through: no longer one to shoot down */
            p->objective = 0;
            p->tx = p->x; p->tz = FROMI(AP_WORLD - 300);
        }
        return ap_steer(g, p, p->tx, FROMI(p->talt), p->tz, 0);
    }
}

void held_fly(Plane *p)
{
    fix h = FMUL(p->v, a3_cos(p->pitch));
    p->x += FMUL(h, a3_sin(p->yaw));
    p->z += FMUL(h, a3_cos(p->yaw));
    p->y += FMUL(p->v, a3_sin(p->pitch));
}
