// SPDX-License-Identifier: MIT
// Copyright (c) 2026 Chris Collins <chris@hitorro.com>

/*
 * ap_fly.c - flying, the guns, bullets and hits, the anti-aircraft shells, (bank 16).
 *
 * port: a part of the original's ap_core.c, its functions unchanged (split for banking; ap_tramp.c).
 */
/* called from other banks through ap_tramp.c, which has the plain names */
#define ap_fly ap_fly_b
#define plane_hit plane_hit_b
#define spawn_bullet spawn_bullet_b
#define bullets bullets_b
#include <string.h>
#include "a3d.h"
#include "ap.h"
#include "ap_int.h"

static void crash(APGame *g, Plane *p, int32_t idx)
{
    p->state = PS_DEAD;
    p->v = 0;
    event(g, APE_CRASH, idx, p->type, p->x, p->y, p->z);
}

void ap_fly(APGame *g, Plane *p, unsigned in)
{
    int32_t tt = ptype[p->type].turn, idx = (int32_t)(p - g->p);
    int32_t pull = (in & AP_IN_NOSEUP ? 1 : 0) - (in & AP_IN_NOSEDN ? 1 : 0);
    int32_t rollin = (in & AP_IN_RIGHT ? 1 : 0) - (in & AP_IN_LEFT ? 1 : 0);
    int32_t eff, cr, sr, k;
    fix thrust, h, gy;

    p->in = in;
    if (in & AP_IN_THR_UP) p->throttle += 5;
    if (in & AP_IN_THR_DN) p->throttle -= 5;
    if (p->throttle > 100) p->throttle = 100;
    if (p->throttle < 0) p->throttle = 0;

    eff = FDIV(p->v, AP_V_CRUISE);
    if (eff > FONE) eff = FONE;
    if (eff < FX(0.3)) eff = FX(0.3);
    if (p->stalled) eff = FX(0.25);

    if (p->state == PS_FALL) {          /* shot down: a burning spiral */
        rollin = 1; pull = 0;
        p->roll += 900;
        p->yaw = (p->yaw + 300) & 0xFFFF;
        if (p->pitch > -9000) p->pitch -= 260;
        p->throttle = 30;
    }

    if (p->on_ground) {
        p->roll = 0;
        p->yaw = (p->yaw + rollin * 200) & 0xFFFF;
        if (p->pitch < 0) p->pitch = 0;
        if (pull > 0 && p->v > V_LIFT) {
            p->on_ground = 0;
            p->pitch = 1400;
            p->y += FX(1.5);
            p->ground_t = 0;
        } else p->pitch = 0;
    } else if (p->state == PS_FLY) {
        k = ROLL_RATE * tt / 100;
        if (rollin) p->roll += (int32_t)((rollin * k * eff) >> 16);
        else if (p->roll > 0) p->roll -= p->roll > LEVEL_RATE ? LEVEL_RATE : p->roll;
        else if (p->roll < 0) p->roll += -p->roll > LEVEL_RATE ? LEVEL_RATE : -p->roll;
        if (p->roll > AP_BANK_MAX) p->roll = AP_BANK_MAX;
        if (p->roll < -AP_BANK_MAX) p->roll = -AP_BANK_MAX;
        cr = a3_cos(p->roll); sr = a3_sin(p->roll);
        k = (PITCH_RATE * tt / 100 * eff) >> 16;
        p->pitch += (int32_t)((pull * k * cr) >> 16);
        p->yaw += (int32_t)((pull * k * sr) >> 16);
        k = (TURN_RATE * tt / 100 * eff) >> 16;
        p->yaw = (p->yaw + (int32_t)((k * sr) >> 16)) & 0xFFFF;
        if (pull <= 0) p->pitch -= (int32_t)((BANK_DROOP * (FONE - cr)) >> 16);
        /* the stall: below flying speed the nose drops and the wings rock */
        if (!p->stalled && p->v < AP_V_STALL) {
            p->stalled = 1;
            if (idx == 0) event(g, APE_STALL, 0, 0, p->x, p->y, p->z);
        } else if (p->stalled && p->v > AP_V_STALL + FX(0.4)) p->stalled = 0;
        if (p->stalled) {
            if (p->pitch > -6000) p->pitch -= 400;
            p->roll += (g->tick & 8) ? 160 : -160;
        }
    }
    if (p->pitch > AP_PITCH_MAX) p->pitch = AP_PITCH_MAX;
    if (p->pitch < -AP_PITCH_MAX) p->pitch = -AP_PITCH_MAX;
    if (p->roll > 32767) p->roll -= 65536;
    if (p->roll < -32768) p->roll += 65536;

    /* speed: thrust against drag and gravity along the flight path */
    thrust = (T_MAX / 100) * p->throttle / 100 * ptype[p->type].thrust;
    p->v += thrust - FMUL(FMUL(p->v, p->v), DRAG) - FMUL(GRAV, a3_sin(p->pitch));
    if (p->on_ground) p->v -= p->throttle < 30 ? FX(0.05) : FX(0.01);
    if (p->v > AP_V_MAX) p->v = AP_V_MAX;
    if (p->v < (p->on_ground ? 0 : FX(0.6))) p->v = p->on_ground ? 0 : FX(0.6);

    h = FMUL(p->v, a3_cos(p->pitch));
    p->x += FMUL(h, a3_sin(p->yaw));
    p->z += FMUL(h, a3_cos(p->yaw));
    p->y += FMUL(p->v, a3_sin(p->pitch));
    if (p->stalled) p->y -= FX(0.6);
    else if (!p->on_ground && p->v < V_LIFT) p->y -= FMUL(V_LIFT - p->v, FX(0.5));   /* slow: the wings hold less */
    if (p->y > AP_CEILING) { p->y = AP_CEILING; if (p->pitch > 0) p->pitch -= 120; }

    /* the edge of the map turns you back */
    if (p->x > FROMI(AP_WORLD) || p->x < -FROMI(AP_WORLD) || p->z > FROMI(AP_WORLD) || p->z < -FROMI(AP_WORLD)) {
        if (p->x > FROMI(AP_WORLD)) p->x = FROMI(AP_WORLD);
        if (p->x < -FROMI(AP_WORLD)) p->x = -FROMI(AP_WORLD);
        if (p->z > FROMI(AP_WORLD)) p->z = FROMI(AP_WORLD);
        if (p->z < -FROMI(AP_WORLD)) p->z = -FROMI(AP_WORLD);
        p->yaw = (ap_angle_to(-p->x, -p->z)) & 0xFFFF;
        if (idx == 0) event(g, APE_EDGE, 0, 0, p->x, p->y, p->z);
    }

    /* the ground */
    gy = ap_ground_y(p->x, p->z);
    if (p->on_ground) {
        p->y = gy;
        if (gy > FX(2)) crash(g, p, idx);       /* taxied into a hill */
    } else if (p->y <= gy + FX(1)) {
        int32_t gentle = p->pitch > -1500 && p->pitch < 2400 && iabs(p->roll) < 2700 && p->v < FX(3.3);
        if (p->state == PS_FLY && gy == 0 && gentle) {
            p->on_ground = 1;
            p->y = 0;
            p->roll = 0;
            p->pitch = 0;
            p->stalled = 0;
            if (idx == 0) { g->landed++; event(g, APE_LANDED, 0, 0, p->x, p->y, p->z); }
        } else {
            p->y = gy;
            crash(g, p, idx);
        }
    }
}

/* ---------- guns ---------- */
void spawn_bullet(APGame *g, int32_t owner, fix x, fix y, fix z, int32_t yaw, int32_t pitch, fix speed)
{
    int k;
    for (k = 0; k < AP_MAX_BULLETS; k++)
        if (!g->b[k].alive) {
            Bullet *b = &g->b[k];
            int32_t cp = a3_cos(pitch);
            b->alive = 1; b->owner = owner; b->life = AP_BULLET_LIFE;
            b->dx = FMUL(speed, FMUL(cp, a3_sin(yaw)));
            b->dy = FMUL(speed, a3_sin(pitch));
            b->dz = FMUL(speed, FMUL(cp, a3_cos(yaw)));
            b->x = x; b->y = y; b->z = z;
            return;
        }
}

/* the closest the segment from a (moving d in one tick) comes to c, against
 * radius r: in sixteenths of a unit */
static int32_t sweep_hit(fix ax, fix ay, fix az, fix dx, fix dy, fix dz, fix cx, fix cy, fix cz, int32_t r)
{
    int32_t wx = (cx - ax) >> 12, wy = (cy - ay) >> 12, wz = (cz - az) >> 12;
    int32_t ux = dx >> 12, uy = dy >> 12, uz = dz >> 12, wd, dd, qx, qy, qz, lim = (40 + r) * 16;
    if (wx > lim || wx < -lim || wy > lim || wy < -lim || wz > lim || wz < -lim) return 0;
    dd = ux * ux + uy * uy + uz * uz;
    wd = wx * ux + wy * uy + wz * uz;
    if (wd < 0) wd = 0;
    if (wd > dd) wd = dd;
    if (dd > 0) {
        /* wd <= dd < 2^19 and |u| < 2^9: the products fit 32 bits */
        qx = wx - wd * ux / dd;
        qy = wy - wd * uy / dd;
        qz = wz - wd * uz / dd;
    } else { qx = wx; qy = wy; qz = wz; }
    return qx * qx + qy * qy + qz * qz < r * r * 256;
}

static void objective_gone(APGame *g)
{
    g->done++;
    event(g, APE_OBJECTIVE, g->done, g->need, 0, 0, 0);
}

void plane_hit(APGame *g, int32_t t, int32_t owner, int32_t dmg)
{
    Plane *p = &g->p[t];
    if (p->state != PS_FLY) return;
    p->hp -= dmg;
    p->hit_t = 0;
    if (owner == 0) { g->hits++; event(g, APE_HIT, t, p->type, p->x, p->y, p->z); }
    if (t == 0) event(g, APE_HURT, owner, dmg, p->x, p->y, p->z);
    if (p->hp > 0) {
        if (t != 0 && p->ai != AI_ROUTE && p->ai != AI_HELD && p->ai != AI_FLEE && owner >= 0 && p->ai != AI_BREAK) {
            p->target = owner;           /* turn on whoever shot */
            p->ai = AI_PURSUE;
        }
        return;
    }
    p->hp = 0;
    p->state = PS_FALL;
    p->on_ground = 0;
    if (t == 0) { event(g, APE_DOWN, owner, 0, p->x, p->y, p->z); return; }
    if (p->side == SIDE_ENEMY) {
        if (owner == 0) { g->kills++; g->score += ptype[p->type].score; }
        event(g, APE_KILL, t, p->type, p->x, p->y, p->z);
        if (p->objective == 1) objective_gone(g);
    } else {
        g->lost++;
        event(g, APE_ALLY_LOST, t, p->type, p->x, p->y, p->z);
    }
}

static void ground_hit(APGame *g, int32_t k, int32_t owner)
{
    Ground *o = &g->gr[k];
    o->hp--;
    if (owner == 0) { g->hits++; event(g, APE_HIT, -1 - k, o->type, o->x, o->y, o->z); }
    if (o->hp > 0) return;
    o->alive = 0;
    if (owner == 0) { g->gkills++; g->score += gtype[o->type].score; }
    event(g, APE_GKILL, k, o->type, o->x, o->y + FROMI(gtype[o->type].cy), o->z);
    if (o->type == GT_LOCO) {           /* the train stops */
        int j;
        for (j = 0; j < g->ngr; j++) if (g->gr[j].line == 1) g->gr[j].ds = 0;
    }
    if (o->objective) objective_gone(g);
}

void bullets(APGame *g)
{
    int k, t;
    for (k = 0; k < AP_MAX_BULLETS; k++) {
        Bullet *b = &g->b[k];
        int32_t side;
        if (!b->alive) continue;
        side = g->p[b->owner].side;
        for (t = 0; t < g->np && b->alive; t++) {
            Plane *p = &g->p[t];
            if (p->state != PS_FLY || p->side == side) continue;
            if (sweep_hit(b->x, b->y, b->z, b->dx, b->dy, b->dz, p->x, p->y, p->z, ptype[p->type].r)) {
                plane_hit(g, t, b->owner, 1);
                b->alive = 0;
            }
        }
        if (side == SIDE_HOME)
            for (t = 0; t < g->ngr && b->alive; t++) {
                Ground *o = &g->gr[t];
                if (!o->alive) continue;
                if (sweep_hit(b->x, b->y, b->z, b->dx, b->dy, b->dz, o->x, o->y + FROMI(gtype[o->type].cy), o->z, gtype[o->type].r)) {
                    ground_hit(g, t, b->owner);
                    b->alive = 0;
                }
            }
        if (!b->alive) continue;
        b->x += b->dx; b->y += b->dy; b->z += b->dz;
        if (--b->life <= 0 || b->y < ap_ground_y(b->x, b->z)) b->alive = 0;
    }
}
