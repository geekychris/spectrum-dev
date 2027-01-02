/*
 * render.c - port: the view from the Swallow's cockpit on Layer 2 (in place of
 * the original's render.c): sky and a horizon that rolls with the bank, the
 * map's fields, river, railway, trenches, road, runways and hills, the ground
 * targets, the other aeroplanes, tracer and shell bursts, painted far to near,
 * and the gun sight with a pointer to the objective.
 *
 * Camera space is in half units: x right, y up, z ahead. In bank 20 with its
 * variables (Makefile BANKED and BANKED_BSS: written before they are read).
 */
#include <stdint.h>
#include <string.h>
#include "render.h"
#include "fix16.h"
#include "fixmath.h"
#include "persp.h"
#include "nextgfx.h"
#include "l2poly.h"

#define FOV     170
#define NEAR    24                      /* half units */
#define FAR     5000                    /* units: nothing past this is drawn */
#define MAXPOLY 200
#define MAXXY   (MAXPOLY * 10)

typedef struct { int16_t x, y, z; } V3;
typedef struct { int16_t key; uint16_t at; uint8_t n, pen; } Poly;
typedef struct {
    Poly poly_[MAXPOLY];
    int16_t xy_[MAXXY];
    uint8_t order_[MAXPOLY], count_[256], start_[256];
} ViewRam;
static ViewRam vr;

static uint16_t npoly, nxy;
static int16_t camx, camy, camz;        /* whole units */
static int16_t cyaw, syaw, cpit, spit, crol, srol;  /* Q14 */

static const uint8_t pens[C_COUNT][3] = {
    { 0, 0, 0 }, { 4, 5, 7 }, { 2, 4, 1 }, { 3, 5, 1 }, { 4, 4, 1 }, { 1, 3, 6 }, { 5, 4, 2 }, { 3, 3, 3 },
    { 3, 2, 1 }, { 4, 4, 4 }, { 2, 3, 1 }, { 1, 2, 0 }, { 5, 4, 3 }, { 4, 2, 1 }, { 2, 5, 7 }, { 1, 2, 5 },
    { 7, 2, 1 }, { 4, 1, 0 }, { 6, 6, 4 }, { 1, 1, 1 }, { 7, 7, 7 }, { 7, 7, 0 }, { 7, 0, 0 }, { 2, 2, 2 },
};

void render_palette(void)
{
    uint8_t i;
    for (i = 0; i < C_COUNT; i++)
        pal_set(1, i, (uint16_t)(pens[i][0] << 6 | pens[i][1] << 3 | pens[i][2]));
}

/* world (whole units) -> camera space */
static void xform(int16_t wx, int16_t wy, int16_t wz, V3 *o)
{
    int16_t dx = (int16_t)((wx - camx) << 1), dy = (int16_t)((wy - camy) << 1), dz = (int16_t)((wz - camz) << 1);
    int16_t x = (int16_t)(mulq14(dx, cyaw) - mulq14(dz, syaw));
    int16_t z = (int16_t)(mulq14(dx, syaw) + mulq14(dz, cyaw));
    int16_t y = (int16_t)(mulq14(dy, cpit) - mulq14(z, spit));
    o->z = (int16_t)(mulq14(z, cpit) + mulq14(dy, spit));
    o->x = (int16_t)(mulq14(x, crol) - mulq14(y, srol));
    o->y = (int16_t)(mulq14(x, srol) + mulq14(y, crol));
}

static void project(const V3 *p, int16_t *sx, int16_t *sy)
{
    uint16_t k = persp_scale((uint16_t)p->z);               /* p->z >= NEAR */
    *sx = persp_x1(p->x, 0, k, 128);
    *sy = persp_y1(p->y, 0, k, 96);
}

static void add_screen(const int16_t *s, uint8_t n, int16_t key, uint8_t pen)
{
    Poly *p;
    uint8_t i, out = 15;
    if (npoly >= MAXPOLY || nxy + 2 * n > MAXXY) return;
    for (i = 0; i < n; i++) {
        int16_t x = s[2 * i], y = s[2 * i + 1];
        out &= (x < 0 ? 1 : 0) | (x > 255 ? 2 : 0) | (y < 0 ? 4 : 0) | (y > 191 ? 8 : 0);
    }
    if (out) return;
    p = &vr.poly_[npoly++];
    p->key = key;
    p->at = nxy;
    p->n = n;
    p->pen = pen;
    memcpy(&vr.xy_[nxy], s, 4 * n);
    nxy += 2 * n;
}

/* a polygon of up to 8 camera space points: clipped at the near plane,
   projected. key 0x7FFF - layer for the ground (painted first), else depth */
static void add(const V3 *v, uint8_t n, int16_t key, uint8_t pen)
{
    static V3 c[10];
    static int16_t s[20];
    uint8_t m = 0, i;
    for (i = 0; i < n; i++) {
        const V3 *a = &v[i], *b = &v[i + 1 == n ? 0 : i + 1];
        uint8_t ain = a->z >= NEAR, bin = b->z >= NEAR;
        if (ain && m < 10) c[m++] = *a;
        if (ain != bin && m < 10) {
            const V3 *in = ain ? a : b, *out = ain ? b : a;
            int16_t num = in->z - NEAR, den = in->z - out->z;
            c[m].x = in->x + muldiv16(out->x - in->x, num, den);
            c[m].y = in->y + muldiv16(out->y - in->y, num, den);
            c[m].z = NEAR;
            m++;
        }
    }
    if (m < 3) return;
    for (i = 0; i < m; i++) project(&c[i], &s[2 * i], &s[2 * i + 1]);
    add_screen(s, m, key, pen);
}

/* ---------- the ground ---------- */
#define LAYER(n) ((int16_t)(0x7F00 - (n) * 64))        /* flat things: in this order, before all else */

/* a flat quad on the ground: corners (x0 z0) (x1 z1) (x2 z2) (x3 z3) */
static void flat(int16_t x0, int16_t z0, int16_t x1, int16_t z1, int16_t x2, int16_t z2, int16_t x3, int16_t z3,
                 uint8_t layer, uint8_t pen)
{
    static V3 q[4];
    xform(x0, 0, z0, &q[0]);
    xform(x1, 0, z1, &q[1]);
    xform(x2, 0, z2, &q[2]);
    xform(x3, 0, z3, &q[3]);
    if (q[0].z < NEAR && q[1].z < NEAR && q[2].z < NEAR && q[3].z < NEAR) return;
    add(q, 4, LAYER(layer), pen);
}

static void rect(int16_t x, int16_t z, int16_t hw, int16_t hl, uint8_t layer, uint8_t pen)
{
    flat(x - hw, z - hl, x - hw, z + hl, x + hw, z + hl, x + hw, z - hl, layer, pen);
}

/* is (x, z) near enough, and not behind? */
static uint8_t seen(int16_t x, int16_t z, int16_t range)
{
    int16_t dx = x - camx, dz = z - camz;
    if (dx > range || dx < -range || dz > range || dz < -range) return 0;
    return mulq14(dx, syaw) + mulq14(dz, cyaw) > -500;
}

/* the sky, and the ground to the horizon */
static void horizon(void)
{
    static int16_t s[8];
    /* the horizon before the roll, above the middle of the screen */
    int16_t h = (int16_t)(-((int32_t)FOV * spit) / (cpit < 2048 ? 2048 : cpit));
    uint8_t i;
    l2p_rect(0, 192, 0, 255, C_SKY);
    for (i = 0; i < 4; i++) {
        int16_t t = (i == 0 || i == 3) ? -700 : 700, y = i < 2 ? h : h - 1200;
        s[2 * i] = 128 + mulq14(t, crol) - mulq14(y, srol);
        s[2 * i + 1] = 96 - (mulq14(t, srol) + mulq14(y, crol));
    }
    l2p_poly(s, 4, C_GROUND);
}

static void fields(void)
{
    int16_t ci = camx / 700, cj = camz / 700, i, j;
    for (j = cj - 3; j <= cj + 3; j++)
        for (i = ci - 3; i <= ci + 3; i++) {
            int16_t x = i * 700, z = j * 700;
            uint8_t k = (uint8_t)(i * 7 + j * 13) % 3;
            if (k == 2 || !seen(x, z, 2200)) continue;
            rect(x, z, 220, 220, 0, k ? C_FIELD1 : C_FIELD2);
        }
}

/* the river, the railway and the trenches run east-west: pieces near the eye */
static void lines(void)
{
    int16_t x0 = (camx / 500) * 500, x;
    for (x = x0 - 2000; x <= x0 + 1500; x += 500) {
        int16_t a = (int16_t)ap_river_z(x), b = (int16_t)ap_river_z(x + 500);
        if (seen(x + 250, a, 2600)) flat(x, a - 60, x, a + 60, x + 500, b + 60, x + 500, b - 60, 1, C_RIVER);
        a = (int16_t)ap_rail_z(x); b = (int16_t)ap_rail_z(x + 500);
        if (seen(x + 250, a, 2200)) flat(x, a - 10, x, a + 10, x + 500, b + 10, x + 500, b - 10, 2, C_RAIL);
    }
    x0 = (camx / 200) * 200;
    for (x = x0 - 800; x <= x0 + 600; x += 200) {
        int16_t a = (int16_t)ap_trench_z(x), b = (int16_t)ap_trench_z(x + 80), c = (int16_t)ap_trench_z(x + 160);
        if (!seen(x + 80, 0, 1200)) continue;
        flat(x, a - 12, x, a + 12, x + 80, b + 12, x + 80, b - 12, 3, C_TRENCH);
        flat(x + 80, b - 12, x + 80, b + 12, x + 160, c + 12, x + 160, c - 12, 3, C_TRENCH);
    }
    /* the road from the depot to the front */
    flat(AP_DEPOT_X - 20, AP_DEPOT_Z, AP_DEPOT_X + 20, AP_DEPOT_Z, -1180, 100, -1220, 100, 4, C_ROAD);
    if (seen(AP_HOME_X, AP_HOME_Z, FAR)) rect(AP_HOME_X, AP_HOME_Z, AP_RUNWAY_W, AP_RUNWAY_L, 5, C_RUNWAY);
    if (seen(AP_ENEMY_X, AP_ENEMY_Z, FAR)) rect(AP_ENEMY_X, AP_ENEMY_Z, 220, 160, 5, C_RUNWAY);
}

/* ---------- standing things ---------- */
static int16_t depth(const V3 *a, const V3 *b) { return (int16_t)((a->z >> 1) + (b->z >> 1)); }

static void hills(void)
{
    static V3 v[5], t[3];
    uint8_t k, i;
    for (k = 0; k < AP_HILLS; k++) {
        const Hill *h = &ap_hills[k];
        if (!seen(h->x, h->z, 3500)) continue;
        xform(h->x - h->r, 0, h->z - h->r, &v[0]);
        xform(h->x + h->r, 0, h->z - h->r, &v[1]);
        xform(h->x + h->r, 0, h->z + h->r, &v[2]);
        xform(h->x - h->r, 0, h->z + h->r, &v[3]);
        xform(h->x, h->h, h->z, &v[4]);
        for (i = 0; i < 4; i++) {
            t[0] = v[i]; t[1] = v[(i + 1) & 3]; t[2] = v[4];
            add(t, 3, depth(&t[0], &t[1]), (i & 1) ? C_HILL2 : C_HILL1);
        }
    }
}

/* a shed: half width, half length, height; the two sides that may show and the roof */
static void box(int16_t x, int16_t y, int16_t z, int16_t w, int16_t l, int16_t h)
{
    static V3 b[4], t[4], q[4];
    uint8_t i;
    for (i = 0; i < 4; i++) {
        int16_t bx = x + ((i == 1 || i == 2) ? w : -w), bz = z + (i >= 2 ? l : -l);
        xform(bx, y, bz, &b[i]);
        xform(bx, y + h, bz, &t[i]);
    }
    for (i = 0; i < 4; i++) {
        uint8_t j = (i + 1) & 3;
        q[0] = b[i]; q[1] = b[j]; q[2] = t[j]; q[3] = t[i];
        add(q, 4, depth(&b[i], &b[j]), (i & 1) ? C_WALL : C_DARK);
    }
    add(t, 4, (int16_t)(depth(&t[0], &t[2]) - 8), C_ROOF);
}

/* a flat many-sided shape facing the eye, radius r units, at a world point */
static void blob(int16_t x, int16_t y, int16_t z, int16_t r, uint8_t pen)
{
    static V3 c, p[6];
    static const int8_t ox[6] = { 0, 14, 14, 0, -14, -14 }, oy[6] = { 16, 8, -8, -16, -8, 8 };
    uint8_t i;
    xform(x, y, z, &c);
    if (c.z < NEAR) return;
    for (i = 0; i < 6; i++) {
        p[i].x = c.x + ((ox[i] * r) >> 3);
        p[i].y = c.y + ((oy[i] * r) >> 3);
        p[i].z = c.z;
    }
    add(p, 6, c.z, pen);
}

static void targets(const APGame *g)
{
    uint8_t k;
    for (k = 0; k < (uint8_t)g->ngr; k++) {
        const Ground *o = &g->gr[k];
        int16_t x = (int16_t)(o->x >> 16), y = (int16_t)(o->y >> 16), z = (int16_t)(o->z >> 16);
        if (!o->alive || !seen(x, z, FAR - 1000)) continue;
        switch ((uint8_t)o->type) {
        case GT_HANGAR: box(x, 0, z, 34, 26, 26); break;
        case GT_DEPOT: box(x, 0, z, 22, 22, 18); break;
        case GT_AA: box(x, 0, z, 9, 9, 8); blob(x, 14, z, 5, C_DARK); break;
        case GT_BALLOON:
            blob(x, y, z, 24, C_BALLOON);
            blob(x, y - 28, z, 5, C_DARK);
            break;
        case GT_LOCO: box(x, 0, z, 18, 8, 16); break;
        case GT_WAGON: box(x, 0, z, 16, 7, 11); break;
        default: box(x, 0, z, 6, 6, 9); break;
        }
    }
}

/* an aeroplane: wings, fuselage and fin, in its own frame (x right, y up, z ahead) */
static const int8_t body[][3] = {
    { -18, 0, 2 }, { 18, 0, 2 }, { 18, 0, -4 }, { -18, 0, -4 },        /* the wings */
    { 0, 0, 10 }, { 3, 0, -2 }, { 0, 0, -13 }, { -3, 0, -2 },          /* the fuselage */
    { 0, 0, -8 }, { 0, 7, -13 }, { 0, 0, -13 },                        /* the fin */
};

static void aircraft(const Plane *p)
{
    static V3 v[11];
    int16_t x = (int16_t)(p->x >> 16), y = (int16_t)(p->y >> 16), z = (int16_t)(p->z >> 16);
    int16_t cy_, sy_, cp, sp, cr, sr;
    uint8_t i, pen;
    V3 c;
    if (p->state == PS_DEAD || !seen(x, z, 2800)) return;
    xform(x, y, z, &c);
    if (c.z < NEAR) return;
    pen = p->side == SIDE_HOME ? C_HOME : C_ENEMY;
    if (c.z > 900) { blob(x, y, z, 7, (uint8_t)(pen + 1)); return; }
    cy_ = (int16_t)(a3_cos((uint16_t)p->yaw) >> 2); sy_ = (int16_t)(a3_sin((uint16_t)p->yaw) >> 2);
    cp = (int16_t)(a3_cos((uint16_t)p->pitch) >> 2); sp = (int16_t)(a3_sin((uint16_t)p->pitch) >> 2);
    cr = (int16_t)(a3_cos((uint16_t)p->roll) >> 2); sr = (int16_t)(a3_sin((uint16_t)p->roll) >> 2);
    for (i = 0; i < 11; i++) {
        int16_t bx = body[i][0], by = body[i][1], bz = body[i][2];
        /* roll (right wing down), pitch (nose up), yaw */
        int16_t rx = mulq14(bx, cr) + mulq14(by, sr), ry = mulq14(by, cr) - mulq14(bx, sr);
        int16_t uy = mulq14(ry, cp) + mulq14(bz, sp), fz = mulq14(bz, cp) - mulq14(ry, sp);
        xform(x + mulq14(rx, cy_) + mulq14(fz, sy_), y + uy, z + mulq14(fz, cy_) - mulq14(rx, sy_), &v[i]);
    }
    add(&v[0], 4, c.z, pen);
    add(&v[4], 4, (int16_t)(c.z - 2), (uint8_t)(pen + 1));
    add(&v[8], 3, (int16_t)(c.z - 4), pen);
    if (p->state == PS_FALL) blob(x, y + 8, z, 6, C_FLAK);     /* burning */
}

static void effects(const APGame *g)
{
    uint8_t k;
    V3 p;
    for (k = 0; k < AP_MAX_FLAK; k++) {
        const Flak *f = &g->fk[k];
        if (f->alive && f->t >= f->fuse)
            blob((int16_t)(f->x >> 16), (int16_t)(f->y >> 16), (int16_t)(f->z >> 16), 12, C_FLAK);
    }
    for (k = 0; k < AP_MAX_BULLETS; k++) {
        const Bullet *b = &g->b[k];
        static int16_t s[8];
        int16_t x, y;
        if (!b->alive) continue;
        xform((int16_t)(b->x >> 16), (int16_t)(b->y >> 16), (int16_t)(b->z >> 16), &p);
        if (p.z < NEAR * 2) continue;
        project(&p, &x, &y);
        s[0] = x - 1; s[1] = y - 1; s[2] = x + 2; s[3] = y - 1; s[4] = x + 2; s[5] = y + 2; s[6] = x - 1; s[7] = y + 2;
        add_screen(s, 4, p.z, C_YELLOW);
    }
}

/* far to near: a counting sort on key / 128 */
static void paint(void)
{
    uint16_t i;
    uint8_t n, k;
    memset(vr.count_, 0, sizeof(vr.count_));
    for (i = 0; i < npoly; i++) vr.count_[255 - (uint8_t)(vr.poly_[i].key >> 7)]++;
    for (k = 0, n = 0;; k++) { vr.start_[k] = n; n += vr.count_[k]; if (k == 255) break; }
    for (i = 0; i < npoly; i++) vr.order_[vr.start_[255 - (uint8_t)(vr.poly_[i].key >> 7)]++] = (uint8_t)i;
    for (i = 0; i < npoly; i++) {
        const Poly *p = &vr.poly_[vr.order_[i]];
        l2p_poly(&vr.xy_[p->at], p->n, p->pen);
    }
}

static void diamond(int16_t x, int16_t y)
{
    static int16_t s[8];
    s[0] = x; s[1] = y - 6; s[2] = x + 5; s[3] = y; s[4] = x; s[5] = y + 6; s[6] = x - 5; s[7] = y;
    l2p_poly(s, 4, C_YELLOW);
}

/* the sight, and an arrow round it towards the objective (or a mark on it) */
static void sight(const APGame *g)
{
    static int16_t s[6];
    fix ox, oz;
    V3 p;
    int16_t x, y;
    l2p_rect(96, 97, 118, 124, C_WHITE);
    l2p_rect(96, 97, 132, 138, C_WHITE);
    l2p_rect(86, 92, 128, 128, C_WHITE);
    l2p_rect(101, 107, 128, 128, C_WHITE);
    if (!ap_objective_pos(g, &ox, &oz)) return;
    xform((int16_t)(ox >> 16), camy, (int16_t)(oz >> 16), &p);
    if (p.z >= NEAR) {
        project(&p, &x, &y);
        if (x >= 8 && x < 248 && y >= 8 && y < 184) { diamond(x, y - 12); return; }
    }
    x = p.x < 0 ? -1 : 1;
    s[0] = 128 + x * 48; s[1] = 96; s[2] = 128 + x * 34; s[3] = 89; s[4] = 128 + x * 34; s[5] = 103;
    l2p_poly(s, 3, C_YELLOW);
}

void render_view(const APGame *g, uint8_t flying)
{
    const Plane *me = &g->p[0];
    persp_fov(FOV);
    camx = (int16_t)(me->x >> 16);
    camy = (int16_t)(me->y >> 16) + 4;
    camz = (int16_t)(me->z >> 16);
    cyaw = (int16_t)(a3_cos((uint16_t)me->yaw) >> 2);
    syaw = (int16_t)(a3_sin((uint16_t)me->yaw) >> 2);
    cpit = (int16_t)(a3_cos((uint16_t)me->pitch) >> 2);
    spit = (int16_t)(a3_sin((uint16_t)me->pitch) >> 2);
    crol = (int16_t)(a3_cos((uint16_t)me->roll) >> 2);
    srol = (int16_t)(a3_sin((uint16_t)me->roll) >> 2);
    npoly = 0;
    nxy = 0;
    l2p_begin();
    horizon();
    fields();
    lines();
    hills();
    targets(g);
    {
        uint8_t k;
        for (k = 1; k < (uint8_t)g->np; k++) aircraft(&g->p[k]);
    }
    effects(g);
    paint();
    if (flying) sight(g);
    l2p_end();
}
