// SPDX-License-Identifier: MIT
// Copyright (c) 2026 Chris Collins <chris@hitorro.com>

/*
 * ap_guns.c - the guns, their heat and jams, and the anti-aircraft shells (bank 21).
 *
 * port: a part of the original's ap_core.c, its functions unchanged (split for banking; ap_tramp.c).
 */
/* called from other banks through ap_tramp.c, which has the plain names */
#define guns guns_b
#define flak flak_b
#include <string.h>
#include "a3d.h"
#include "ap.h"
#include "ap_int.h"

/* ---------- flying ---------- */
static void forward(const Plane *p, fix *fx, fix *fy, fix *fz)
{
    int32_t cp = a3_cos(p->pitch);
    *fx = FMUL(cp, a3_sin(p->yaw));
    *fy = a3_sin(p->pitch);
    *fz = FMUL(cp, a3_cos(p->yaw));
}

void guns(APGame *g, int32_t idx, int32_t firing)
{
    Plane *p = &g->p[idx];
    if (p->gun_cd > 0) p->gun_cd--;
    if (p->heat > 0) p->heat -= 2;
    if (p->heat < 0) p->heat = 0;
    if (p->jam > 0) {
        if (--p->jam == 0 && idx == 0) event(g, APE_UNJAM, 0, 0, p->x, p->y, p->z);
        return;
    }
    if (!firing || p->gun_cd > 0 || p->ammo <= 0 || !ptype[p->type].gun || p->state != PS_FLY || p->on_ground) return;
    {
        int32_t sc = ptype[p->type].scatter, yaw = p->yaw, pitch = p->pitch;
        fix fx, fy, fz, side = p->gun_side ? FX(4) : -FX(4);
        if (sc) {
            yaw += (int32_t)(ap_rand(g) % (uint32_t)(2 * sc)) - sc;
            pitch += (int32_t)(ap_rand(g) % (uint32_t)(2 * sc)) - sc;
        }
        int32_t n = ptype[p->type].gun;
        forward(p, &fx, &fy, &fz);
        while (n-- > 0 && p->ammo > 0) {    /* one gun, or both of a twin at once */
            spawn_bullet(g, idx, p->x + 10 * fx + FMUL(side, a3_cos(p->yaw)), p->y + 10 * fy,
                         p->z + 10 * fz - FMUL(side, a3_sin(p->yaw)), yaw, pitch, p->v + AP_BULLET_V);
            side = -side;
            p->ammo--;
            if (idx == 0) g->shots++;   /* rounds fired */
        }
    }
    p->gun_side ^= 1;
    p->gun_cd = 2;
    if (idx == 0) {
        p->heat += 7;
        event(g, APE_FIRE, 0, 0, p->x, p->y, p->z);
        if (p->heat >= AP_JAM_HEAT) {
            p->jam = AP_JAM_TICKS;
            event(g, APE_JAM, 0, 0, p->x, p->y, p->z);
        }
    }
}

/* ---------- anti-aircraft guns ---------- */
void flak(APGame *g)
{
    Plane *p = &g->p[0];
    int k;
    for (k = 0; k < g->ngr; k++) {
        Ground *o = &g->gr[k];
        int32_t dx, dz, d, alt;
        if (o->type != GT_AA || !o->alive) continue;
        if (o->cd > 0) { o->cd--; continue; }
        if (p->state != PS_FLY || p->on_ground || g->phase >= PH_DONE) continue;
        dx = (p->x - o->x) >> 16; dz = (p->z - o->z) >> 16; alt = p->y >> 16;
        d = a3_hypot(dx, dz);
        if (d > 1400 || alt < 50) continue;
        {
            int j, fuse = 18 + (int32_t)(a3_hypot(d, alt) / 90);
            int32_t err = 36 + d / 9 + (alt < 200 ? (200 - alt) / 2 : 0);   /* hard to lay on a low aeroplane */
            fix h = FMUL(p->v, a3_cos(p->pitch));
            for (j = 0; j < AP_MAX_FLAK; j++)
                if (!g->fk[j].alive) {
                    Flak *f = &g->fk[j];
                    f->alive = 1; f->t = 0; f->fuse = fuse;
                    f->x = p->x + FMUL(h, a3_sin(p->yaw)) * fuse + FROMI((int32_t)(ap_rand(g) % (uint32_t)(2 * err)) - err);
                    f->y = p->y + FMUL(p->v, a3_sin(p->pitch)) * fuse + FROMI((int32_t)(ap_rand(g) % (uint32_t)err) - err / 2);
                    f->z = p->z + FMUL(h, a3_cos(p->yaw)) * fuse + FROMI((int32_t)(ap_rand(g) % (uint32_t)(2 * err)) - err);
                    break;
                }
            o->cd = 60 + (int32_t)(ap_rand(g) % 40);
        }
    }
    for (k = 0; k < AP_MAX_FLAK; k++) {
        Flak *f = &g->fk[k];
        if (!f->alive) continue;
        f->t++;
        if (f->t == f->fuse) {
            int32_t d = (int32_t)(fhypot3(p->x - f->x, p->y - f->y, p->z - f->z) >> 16);
            event(g, APE_FLAK, k, 0, f->x, f->y, f->z);
            if (p->state == PS_FLY && d < 42) plane_hit(g, 0, -1, d < 20 ? 3 : 1);
        }
        if (f->t > f->fuse + 30) f->alive = 0;
    }
}
