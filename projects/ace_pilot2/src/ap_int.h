/* ap_int.h - port: what the parts of the original's ap_core.c share. */
#ifndef AP_INT_H
#define AP_INT_H

/* the flight model, per tick */
#define T_MAX       FX(0.052)           /* full throttle's thrust: level flight at 3.6 */
#define DRAG        FX(0.004)           /* times v squared */
#define GRAV        FX(0.06)            /* times the sine of the pitch */
#define ROLL_RATE   700
#define LEVEL_RATE  140                 /* the bank eases off by itself */
#define PITCH_RATE  300
#define TURN_RATE   360                 /* yaw a tick at a 90-degree bank */
#define BANK_DROOP  60                  /* the nose drops in a bank, unless pulled */
#define V_LIFT      FX(2.6)             /* slower than this, it sinks */

typedef struct { int32_t thrust, turn, hp, r, gun, rear, score, scatter; } PlaneType;
typedef struct { int32_t hp, r, cy, score; } GroundType;
extern const PlaneType ptype[PT_COUNT];
extern const GroundType gtype[GT_COUNT];

static int32_t iabs(int32_t a) { return a < 0 ? -a : a; }
static fix fabs_(fix a) { return a < 0 ? -a : a; }
static int16_t sang(int32_t a) { return (int16_t)(a & 0xFFFF); }   /* an angle difference, signed */

unsigned ap_bot(APGame *g);
void ap_fly(APGame *g, Plane *p, unsigned in);
void ap_load_mission(APGame *g, int32_t mission);
void ap_new_game(APGame *g, uint32_t seed, int32_t mission);
int32_t ap_next(APGame *g);
int32_t ap_objective_pos(const APGame *g, fix *x, fix *z);
void ap_objective_text(const APGame *g, char *buf);
uint32_t ap_state_hash(const APGame *g);
unsigned ap_steer(const APGame *g, const Plane *p, fix tx, fix ty, fix tz, int32_t hard);
void bullets(APGame *g);
void event(APGame *g, int32_t type, int32_t a, int32_t b, fix x, fix y, fix z);
unsigned fighter(APGame *g, int32_t idx);
void flak(APGame *g);
void guns(APGame *g, int32_t idx, int32_t firing);
void held_fly(Plane *p);
int32_t home_dist(fix x, fix z);
void lead(const Plane *p, const Plane *t, fix *ax, fix *ay, fix *az);
void mission_update(APGame *g);
void move_ground(APGame *g);
int32_t nearest_foe(const APGame *g, int32_t idx, int32_t range);
int32_t off_nose(const Plane *p, fix x, fix y, fix z);
void plane_hit(APGame *g, int32_t t, int32_t owner, int32_t dmg);
void rear_gun(APGame *g, int32_t idx);
unsigned route_flyer(APGame *g, int32_t idx);
void spawn_bullet(APGame *g, int32_t owner, fix x, fix y, fix z, int32_t yaw, int32_t pitch, fix speed);

#endif
