// SPDX-License-Identifier: MIT
// Copyright (c) 2026 Chris Collins <chris@hitorro.com>

/*
 * ap_data.c - the simulation's tables and small helpers, and the tick: in the main memory, used by every bank.
 *
 * port: a part of the original's ap_core.c, its functions unchanged (split for banking; ap_tramp.c).
 */
#include <string.h>
#include "a3d.h"
#include "ap.h"
#include "ap_int.h"

/* hills, clear of the river, the railway, the roads and the aerodromes */
const Hill ap_hills[AP_HILLS] = {
    { -3200, -1800, 600, 170 }, { 2200, -2600, 700, 200 }, { -2000, -3800, 500, 140 }, { 900, -1200, 450, 110 },
    { 3800, -900, 600, 180 }, { -4200, -600, 550, 150 }, { 400, -4300, 650, 190 }, { -400, 1800, 480, 150 },
    { 3000, 2000, 480, 170 }, { -4000, 1700, 600, 160 }, { 500, 3600, 450, 130 }, { -1800, 4300, 700, 220 },
    { 4200, 4000, 600, 200 }, { 3600, -3600, 500, 150 }, { -5200, 3600, 700, 230 }, { 5200, 1500, 480, 160 },
};

/* per type: thrust and turn (percent), hit points, size, a forward gun,
 * a rear gunner, the score for it, the aim's scatter */
const PlaneType ptype[PT_COUNT] = {
    { 100, 110, AP_HP, 10, 2, 0, 0, 0 },
    { 86, 70, 16, 12, 0, 1, 0, 500 },
    { 96, 96, 10, 10, 1, 0, 100, 760 },
    { 103, 100, 14, 10, 1, 0, 150, 640 },
    { 82, 62, 22, 14, 0, 1, 200, 800 },
    { 110, 108, 26, 10, 2, 0, 600, 560 },
};

/* ground things: hit points, radius, the middle's height, score */
const GroundType gtype[GT_COUNT] = {
    { 16, 32, 14, 150 }, { 10, 22, 10, 120 }, { 6, 14, 6, 80 }, { 8, 20, 0, 250 },
    { 12, 16, 10, 200 }, { 8, 16, 10, 60 }, { 5, 10, 6, 50 },
};

uint32_t ap_rand(APGame *g) { return a3_rand(&g->rng); }

void event(APGame *g, int32_t type, int32_t a, int32_t b, fix x, fix y, fix z)
{
    APEvent *e;
    if (g->nev >= AP_MAX_EVENTS) return;
    e = &g->ev[g->nev++];
    e->type = type; e->a = a; e->b = b; e->x = x; e->y = y; e->z = z;
}

int32_t ap_pop_event(APGame *g, APEvent *e)
{
    if (g->nev <= 0) return 0;
    *e = g->ev[0];
    g->nev--;
    memmove(&g->ev[0], &g->ev[1], (size_t)g->nev * sizeof(APEvent));
    return 1;
}

/* ---------- the map ---------- */
int32_t ap_angle_to(fix dx, fix dz) { return ap_atan2(dx >> 4, dz >> 4); }

int32_t ap_river_z(int32_t x) { return 900 + ((350 * a3_sin((int32_t)(x * 7))) >> 16); }

int32_t ap_rail_z(int32_t x) { return AP_RAIL_Z + ((150 * a3_sin((int32_t)(x * 9))) >> 16); }

int32_t ap_trench_z(int32_t x)
{
    int32_t t = (x + 70000) % 160;      /* a zigzag: 160 units a tooth */
    return (t < 80 ? t : 160 - t) / 2 - 20;
}

void ap_road_pos(fix s, fix *x, fix *z)
{
    /* Orme depot (-2500, 2000) to the front at (-1200, 100) */
    int32_t f = (int32_t)(s >> 8) * 256 / (AP_ROAD_LEN >> 16);   /* 0..65536 */
    *x = FROMI(AP_DEPOT_X) + 1300 * f;
    *z = FROMI(AP_DEPOT_Z) - 1900 * f;
}

fix ap_ground_y(fix x, fix z)
{
    int32_t wx = x >> 16, wz = z >> 16;
    fix best = 0;
    int k;
    for (k = 0; k < AP_HILLS; k++) {
        const Hill *h = &ap_hills[k];
        int32_t dx = wx - h->x, dz = wz - h->z, d;
        fix y;
        if (dx > h->r || dx < -h->r || dz > h->r || dz < -h->r) continue;
        d = a3_hypot(dx, dz);
        if (d >= h->r) continue;
        y = (FROMI(h->h) / h->r) * (h->r - d);
        if (y > best) best = y;
    }
    return best;
}

int32_t ap_on_runway(fix x, fix z)
{
    int32_t dx = (x >> 16) - AP_HOME_X, dz = (z >> 16) - AP_HOME_Z;
    return dx > -AP_RUNWAY_W && dx < AP_RUNWAY_W && dz > -AP_RUNWAY_L && dz < AP_RUNWAY_L;
}

int32_t home_dist(fix x, fix z)
{
    return a3_hypot((x >> 16) - AP_HOME_X, (z >> 16) - AP_HOME_Z);
}

int32_t ap_rank(int32_t score)
{
    return score >= 16000 ? 4 : score >= 10000 ? 3 : score >= 5500 ? 2 : score >= 2200 ? 1 : 0;
}

int32_t ap_enemies_left(const APGame *g)
{
    int32_t k, n = 0;
    for (k = 1; k < g->np; k++) if (g->p[k].side == SIDE_ENEMY && g->p[k].state == PS_FLY) n++;
    return n;
}
