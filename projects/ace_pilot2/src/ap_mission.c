// SPDX-License-Identifier: MIT
// Copyright (c) 2026 Chris Collins <chris@hitorro.com>

/*
 * ap_mission.c - the missions, the campaign (bank 19).
 *
 * port: a part of the original's ap_core.c, its functions unchanged (split for banking; ap_tramp.c).
 */
/* called from other banks through ap_tramp.c, which has the plain names */
#define ap_load_mission ap_load_mission_b
#define ap_new_game ap_new_game_b
#define ap_next ap_next_b
#define mission_update mission_update_b
#include <string.h>
#include "a3d.h"
#include "ap.h"
#include "ap_int.h"

/* ---------- setting up ---------- */
int32_t ap_add_plane(APGame *g, int32_t type, int32_t side, fix x, fix y, fix z, int32_t yaw)
{
    Plane *p;
    int k;
    for (k = 1; k < AP_MAX_PLANES; k++) if (k >= g->np || g->p[k].state == PS_DEAD) break;
    if (k >= AP_MAX_PLANES) return -1;
    if (k >= g->np) g->np = k + 1;
    p = &g->p[k];
    memset(p, 0, sizeof(*p));
    p->type = type; p->side = side; p->state = PS_FLY;
    p->hp = p->maxhp = ptype[type].hp;
    p->x = x; p->y = y; p->z = z; p->yaw = yaw & 0xFFFF;
    p->v = AP_V_CRUISE * 9 / 10;
    p->throttle = 100;
    p->ammo = 9999;
    p->ai = (type == PT_HERON || type == PT_OX) ? AI_ROUTE : AI_PATROL;
    p->tx = x; p->tz = z; p->talt = y >> 16;
    p->target = -1;
    p->hit_t = 999;
    return k;
}

int32_t ap_add_ground(APGame *g, int32_t type, fix x, fix y, fix z, int32_t yaw, int32_t objective)
{
    Ground *o;
    if (g->ngr >= AP_MAX_GROUND) return -1;
    o = &g->gr[g->ngr];
    memset(o, 0, sizeof(*o));
    o->type = type; o->alive = 1; o->hp = gtype[type].hp; o->objective = objective;
    o->x = x; o->y = y; o->z = z; o->yaw = yaw & 0xFFFF;
    o->cd = 30 + g->ngr * 7;
    if (objective) g->need += 0;        /* the mission sets need */
    return g->ngr++;
}

static int32_t add_on_rail(APGame *g, int32_t type, int32_t x, fix ds, int32_t objective)
{
    int k = ap_add_ground(g, type, FROMI(x), 0, FROMI(ap_rail_z(x)), 16384, objective);
    if (k >= 0) { g->gr[k].line = 1; g->gr[k].s = FROMI(x); g->gr[k].ds = ds; }
    return k;
}

static int32_t add_on_road(APGame *g, int32_t s, fix ds)
{
    fix x, z;
    int k;
    ap_road_pos(FROMI(s), &x, &z);
    k = ap_add_ground(g, GT_TRUCK, x, 0, z, 0, 0);
    if (k >= 0) { g->gr[k].line = 2; g->gr[k].s = FROMI(s); g->gr[k].ds = ds; }
    return k;
}

static void wp(Waypoint *w, int32_t x, int32_t z, int32_t alt) { w->x = FROMI(x); w->z = FROMI(z); w->alt = alt; }

static int32_t enemy(APGame *g, int32_t type, int32_t x, int32_t alt, int32_t z, int32_t yaw, int32_t px, int32_t pz)
{
    int k = ap_add_plane(g, type, SIDE_ENEMY, FROMI(x), FROMI(alt), FROMI(z), yaw);
    if (k > 0) { g->p[k].tx = FROMI(px); g->p[k].tz = FROMI(pz); g->p[k].talt = alt; }
    return k;
}

void ap_load_mission(APGame *g, int32_t mission)
{
    Plane *p = &g->p[0];
    int k;
    if (mission < 1) mission = 1;
    if (mission > AP_MISSIONS) mission = AP_MISSIONS;
    g->mission = mission;
    g->phase = PH_OUT;
    g->end_t = 0;
    g->mtick = 0;
    g->np = 1;
    g->ngr = 0;
    g->nwp = g->wp_next = 0;
    g->nroute = 0;
    g->loiter = 0;
    g->need = g->done = 0;
    g->lost = 0;
    g->lost_max = 99;
    g->wave_t = 0;
    g->wave_n = 0;
    g->bot_mode = g->bot_t = 0;
    memset(g->b, 0, sizeof(g->b));
    memset(g->fk, 0, sizeof(g->fk));
    memset(p, 0, sizeof(*p));
    p->type = PT_SWALLOW; p->side = SIDE_HOME; p->state = PS_FLY;
    p->hp = p->maxhp = AP_HP;
    p->x = FROMI(AP_HOME_X); p->y = FROMI(300); p->z = FROMI(AP_HOME_Z + 500);
    p->yaw = 0;
    p->v = AP_V_CRUISE;
    p->throttle = 100;
    p->ammo = AP_AMMO;
    p->target = -1;
    p->hit_t = 999;
    switch (mission) {
    case 1:                             /* the patrol line; Wasps after the first marker */
        wp(&g->wp[0], -1800, 150, 320); wp(&g->wp[1], 0, 650, 320); wp(&g->wp[2], 1800, 150, 320);
        g->nwp = 3;
        g->wave_n = 2;
        break;
    case 2:                             /* two balloons, their guns, a Wasp */
        ap_add_ground(g, GT_BALLOON, FROMI(-1400), FROMI(230), FROMI(800), 0, 1);
        ap_add_ground(g, GT_BALLOON, FROMI(1300), FROMI(230), FROMI(700), 0, 1);
        ap_add_ground(g, GT_AA, FROMI(-1280), 0, FROMI(960), 0, 0);
        ap_add_ground(g, GT_AA, FROMI(-1560), 0, FROMI(640), 0, 0);
        ap_add_ground(g, GT_AA, FROMI(1180), 0, FROMI(860), 0, 0);
        ap_add_ground(g, GT_AA, FROMI(1460), 0, FROMI(580), 0, 0);
        enemy(g, PT_WASP, 0, 380, 1400, 0x8000, 0, 900);
        g->need = 2;
        break;
    case 3:                             /* the Herons to Orme and back */
        for (k = 0; k < 2; k++) {
            int32_t h = ap_add_plane(g, PT_HERON, SIDE_HOME, p->x + FROMI(k ? 90 : -90), FROMI(280), p->z + FROMI(60), 0);
            g->p[h].talt = 280;
        }
        wp(&g->route[0], -1500, 300, 300);
        wp(&g->route[1], AP_DEPOT_X, AP_DEPOT_Z, 300);
        g->nroute = 2;
        g->loiter = 180;
        ap_add_ground(g, GT_AA, FROMI(AP_DEPOT_X + 120), 0, FROMI(AP_DEPOT_Z - 80), 0, 0);
        ap_add_ground(g, GT_AA, FROMI(AP_DEPOT_X - 110), 0, FROMI(AP_DEPOT_Z + 90), 0, 0);
        g->lost_max = 2;
        g->wave_n = 2;                  /* two waves of two Wasps */
        g->need = 1;
        break;
    case 4:                             /* the train: an engine, four wagons, one of them guns */
        add_on_rail(g, GT_LOCO, -4300, FX(1.3), 1);
        add_on_rail(g, GT_WAGON, -4340, FX(1.3), 1);
        add_on_rail(g, GT_WAGON, -4380, FX(1.3), 1);
        add_on_rail(g, GT_AA, -4420, FX(1.3), 0);
        add_on_rail(g, GT_WAGON, -4460, FX(1.3), 1);
        enemy(g, PT_HORNET, -2600, 420, 2900, 0x8000, -2600, 2700);
        enemy(g, PT_HORNET, -2400, 460, 3000, 0x8000, -2600, 2700);
        g->need = 3;
        break;
    case 5:                             /* the bombers, in two waves */
        wp(&g->route[0], -300, -1200, 260);
        g->nroute = 1;
        for (k = 0; k < 2; k++) {
            int32_t o = enemy(g, PT_OX, -800 + k * 140, 340, 5000 + k * 80, 0x8000, -300, -1200);
            g->p[o].objective = 1;
        }
        enemy(g, PT_HORNET, -700, 420, 5200, 0x8000, -300, 1200);   /* their escort */
        g->wave_n = 1;
        g->need = 4;
        g->lost_max = 2;
        break;
    case 6:                             /* Orme: four dumps, guns, lorries, Wasps */
        ap_add_ground(g, GT_DEPOT, FROMI(AP_DEPOT_X - 60), 0, FROMI(AP_DEPOT_Z - 40), 0, 1);
        ap_add_ground(g, GT_DEPOT, FROMI(AP_DEPOT_X + 60), 0, FROMI(AP_DEPOT_Z - 40), 0, 1);
        ap_add_ground(g, GT_DEPOT, FROMI(AP_DEPOT_X - 60), 0, FROMI(AP_DEPOT_Z + 50), 0, 1);
        ap_add_ground(g, GT_DEPOT, FROMI(AP_DEPOT_X + 60), 0, FROMI(AP_DEPOT_Z + 50), 0, 1);
        ap_add_ground(g, GT_AA, FROMI(AP_DEPOT_X + 170), 0, FROMI(AP_DEPOT_Z), 0, 0);
        ap_add_ground(g, GT_AA, FROMI(AP_DEPOT_X - 170), 0, FROMI(AP_DEPOT_Z + 20), 0, 0);
        add_on_road(g, 300, FX(0.9));
        add_on_road(g, 900, FX(0.9));
        add_on_road(g, 1600, FX(-0.9));
        enemy(g, PT_WASP, -2300, 400, 2600, 0x8000, AP_DEPOT_X, AP_DEPOT_Z);
        enemy(g, PT_WASP, -2700, 430, 2700, 0x8000, AP_DEPOT_X, AP_DEPOT_Z);
        g->need = 4;
        break;
    case 7:                             /* Kessin: three hangars, three guns, Hornets */
        for (k = 0; k < 3; k++)
            ap_add_ground(g, GT_HANGAR, FROMI(AP_ENEMY_X - 130 + k * 130), 0, FROMI(AP_ENEMY_Z + 90), 0, 1);
        ap_add_ground(g, GT_AA, FROMI(AP_ENEMY_X - 260), 0, FROMI(AP_ENEMY_Z - 60), 0, 0);
        ap_add_ground(g, GT_AA, FROMI(AP_ENEMY_X + 260), 0, FROMI(AP_ENEMY_Z - 40), 0, 0);
        ap_add_ground(g, GT_AA, FROMI(AP_ENEMY_X), 0, FROMI(AP_ENEMY_Z - 250), 0, 0);
        enemy(g, PT_HORNET, AP_ENEMY_X - 300, 420, AP_ENEMY_Z - 900, 0x8000, AP_ENEMY_X, AP_ENEMY_Z - 600);
        enemy(g, PT_HORNET, AP_ENEMY_X + 300, 460, AP_ENEMY_Z - 1000, 0x8000, AP_ENEMY_X, AP_ENEMY_Z - 600);
        g->wave_n = 1;                  /* one more takes off when a hangar burns */
        g->need = 3;
        break;
    default: {                          /* the ace and his wingmen, who wait above */
        int32_t f = enemy(g, PT_FALCON, 0, 480, 2600, 0x8000, 0, 600);
        g->p[f].objective = 1;
        k = enemy(g, PT_HORNET, -160, 640, 2700, 0x8000, -300, 900);
        g->p[k].objective = 2;
        k = enemy(g, PT_HORNET, 160, 660, 2700, 0x8000, 300, 900);
        g->p[k].objective = 2;
        g->need = 1;
        break;
    }
    }
}

void ap_new_game(APGame *g, uint32_t seed, int32_t mission)
{
    memset(g, 0, sizeof(*g));
    g->seed = seed;
    g->rng = seed * 2654435761UL + 1;
    g->lives = AP_LIVES;
    ap_load_mission(g, mission);
}

int32_t ap_next(APGame *g)
{
    if (g->over || g->won) return 0;
    if (g->phase == PH_DONE) {
        if (g->mission >= AP_MISSIONS) { g->won = 1; return 0; }
        ap_load_mission(g, g->mission + 1);
    } else if (g->phase == PH_FAILED) {
        g->lives--;
        if (g->lives <= 0) { g->over = 1; return 0; }
        ap_load_mission(g, g->mission);
    }
    return 1;
}

/* ---------- the mission's progress ---------- */
void mission_update(APGame *g)
{
    Plane *p = &g->p[0];
    int k, n;
    if (g->phase >= PH_DONE) return;
    /* the patrol line */
    if (g->wp_next < g->nwp) {
        const Waypoint *w = &g->wp[g->wp_next];
        if (a3_hypot((w->x - p->x) >> 16, (w->z - p->z) >> 16) < 260) {
            g->wp_next++;
            g->score += 100;
            event(g, APE_WAYPOINT, g->wp_next, g->nwp, w->x, FROMI(w->alt), w->z);
        }
    }
    switch (g->mission) {
    case 1:
        if (g->wave_n && g->wp_next >= 1) {
            g->wave_n = 0;
            enemy(g, PT_WASP, 0, 420, 2300, 0x8000, 0, 600);
            enemy(g, PT_WASP, 200, 460, 2400, 0x8000, 600, 600);
        }
        if (g->phase == PH_OUT && g->wp_next >= g->nwp) { g->phase = PH_HOME; event(g, APE_HOMEWARD, 0, 0, 0, 0, 0); }
        break;
    case 3:
        for (k = 1, n = 0; k < g->np; k++) if (g->p[k].type == PT_HERON && g->p[k].state == PS_FLY && g->p[k].wp >= 1) n++;
        if (g->wave_n == 2 && n) {
            g->wave_n = 1;
            enemy(g, PT_WASP, -1900, 420, 2200, 0x8000, -1500, 900);
            enemy(g, PT_WASP, -1700, 450, 2300, 0x8000, -1500, 900);
        }
        for (k = 1, n = 0; k < g->np; k++) if (g->p[k].type == PT_HERON && g->p[k].ai_t > 0 && g->p[k].wp >= g->nroute) n++;
        if (g->wave_n == 1 && n) {
            g->wave_n = 0;
            enemy(g, PT_WASP, -3800, 450, 3200, 0x6000, AP_DEPOT_X, AP_DEPOT_Z);
            enemy(g, PT_WASP, -1200, 430, 3400, 0xA000, AP_DEPOT_X, AP_DEPOT_Z);
        }
        for (k = 1, n = 0; k < g->np; k++) if (g->p[k].type == PT_HERON && g->p[k].home && g->p[k].state == PS_FLY) n++;
        if (g->phase == PH_OUT && n > 0) {
            int32_t flying = 0;
            for (k = 1; k < g->np; k++) if (g->p[k].type == PT_HERON && g->p[k].state == PS_FLY && !g->p[k].home) flying++;
            if (!flying) { g->done = 1; event(g, APE_OBJECTIVE, 1, 1, 0, 0, 0); }
        }
        break;
    case 4: {
        const Ground *loco = &g->gr[0];
        if (g->phase == PH_OUT && loco->alive && loco->s > FROMI(4600)) {
            g->phase = PH_FAILED; g->end_t = AP_END_TICKS;
            event(g, APE_FAILED, 1, 0, loco->x, 0, loco->z);
        }
        break;
    }
    case 5:
        if (g->wave_n && g->mtick >= 900) {
            g->wave_n = 0;
            for (k = 0; k < 2; k++) {
                int32_t o = enemy(g, PT_OX, 700 + k * 150, 360, 5200 + k * 70, 0x8000, -300, -1200);
                if (o > 0) g->p[o].objective = 1;
            }
        }
        break;
    case 7:
        if (g->wave_n && g->done >= 1) {
            g->wave_n = 0;
            k = enemy(g, PT_HORNET, AP_ENEMY_X, 30, AP_ENEMY_Z - 300, 0x8000, AP_ENEMY_X, AP_ENEMY_Z - 600);
            if (k > 0) { g->p[k].ai = AI_CLIMB; g->p[k].ai_t = 60; }
        }
        break;
    }
    if (g->phase == PH_OUT && g->lost >= g->lost_max) {
        g->phase = PH_FAILED; g->end_t = AP_END_TICKS;
        event(g, APE_FAILED, 2, g->lost, 0, 0, 0);
        return;
    }
    if (g->phase == PH_OUT && g->need > 0 && g->done >= g->need) {
        g->phase = PH_HOME;
        g->score += 300;
        event(g, APE_HOMEWARD, 0, 0, 0, 0, 0);
    }
    if (g->phase == PH_HOME && p->state == PS_FLY && home_dist(p->x, p->z) < AP_HOME_R) {
        g->phase = PH_DONE;
        g->end_t = AP_END_TICKS;
        g->missions_flown++;
        g->score += 1000 + 20 * p->hp;
        event(g, APE_DONE, g->mission, 0, p->x, p->y, p->z);
    }
}
