/*
 * ap_tramp.c - port: the simulation is six 16K banks at 0x0000 (Makefile
 * BANKED), so a call from one part into another goes through here, in the main
 * memory: map the bank, call, put the caller's back. On the host (no banks)
 * each is a plain call (tools/host_check.c).
 */
#include <stdint.h>
#include "ap.h"
#include "ap_int.h"
#ifdef __SDCC
#include "zxbank.h"
#define ENTER(bank) uint16_t old = bank_mapped(); BANK_MAP(bank)
#define LEAVE() do { ZXN_WRITE_MMU0((uint8_t)(old >> 8)); ZXN_WRITE_MMU1((uint8_t)old); } while (0)
#else
#define ENTER(bank) ((void)0)
#define LEAVE() ((void)0)
#endif

void ap_fly_b(APGame *g, Plane *p, unsigned in);
void ap_fly(APGame *g, Plane *p, unsigned in)
{
    ENTER(16);
    ap_fly_b(g, p, in);
    LEAVE();
}
void guns_b(APGame *g, int32_t idx, int32_t firing);
void guns(APGame *g, int32_t idx, int32_t firing)
{
    ENTER(21);
    guns_b(g, idx, firing);
    LEAVE();
}
void plane_hit_b(APGame *g, int32_t t, int32_t owner, int32_t dmg);
void plane_hit(APGame *g, int32_t t, int32_t owner, int32_t dmg)
{
    ENTER(16);
    plane_hit_b(g, t, owner, dmg);
    LEAVE();
}
void spawn_bullet_b(APGame *g, int32_t owner, fix x, fix y, fix z, int32_t yaw, int32_t pitch, fix speed);
void spawn_bullet(APGame *g, int32_t owner, fix x, fix y, fix z, int32_t yaw, int32_t pitch, fix speed)
{
    ENTER(16);
    spawn_bullet_b(g, owner, x, y, z, yaw, pitch, speed);
    LEAVE();
}
void bullets_b(APGame *g);
void bullets(APGame *g)
{
    ENTER(16);
    bullets_b(g);
    LEAVE();
}
void flak_b(APGame *g);
void flak(APGame *g)
{
    ENTER(21);
    flak_b(g);
    LEAVE();
}

unsigned ap_steer_b(const APGame *g, const Plane *p, fix tx, fix ty, fix tz, int32_t hard);
unsigned ap_steer(const APGame *g, const Plane *p, fix tx, fix ty, fix tz, int32_t hard)
{
    ENTER(17);
    unsigned r = ap_steer_b(g, p, tx, ty, tz, hard);
    LEAVE();
    return r;
}
void lead_b(const Plane *p, const Plane *t, fix *ax, fix *ay, fix *az);
void lead(const Plane *p, const Plane *t, fix *ax, fix *ay, fix *az)
{
    ENTER(17);
    lead_b(p, t, ax, ay, az);
    LEAVE();
}
int32_t off_nose_b(const Plane *p, fix x, fix y, fix z);
int32_t off_nose(const Plane *p, fix x, fix y, fix z)
{
    ENTER(17);
    int32_t r = off_nose_b(p, x, y, z);
    LEAVE();
    return r;
}
int32_t nearest_foe_b(const APGame *g, int32_t idx, int32_t range);
int32_t nearest_foe(const APGame *g, int32_t idx, int32_t range)
{
    ENTER(17);
    int32_t r = nearest_foe_b(g, idx, range);
    LEAVE();
    return r;
}
void rear_gun_b(APGame *g, int32_t idx);
void rear_gun(APGame *g, int32_t idx)
{
    ENTER(17);
    rear_gun_b(g, idx);
    LEAVE();
}
unsigned fighter_b(APGame *g, int32_t idx);
unsigned fighter(APGame *g, int32_t idx)
{
    ENTER(17);
    unsigned r = fighter_b(g, idx);
    LEAVE();
    return r;
}
unsigned route_flyer_b(APGame *g, int32_t idx);
unsigned route_flyer(APGame *g, int32_t idx)
{
    ENTER(17);
    unsigned r = route_flyer_b(g, idx);
    LEAVE();
    return r;
}
void held_fly_b(Plane *p);
void held_fly(Plane *p)
{
    ENTER(17);
    held_fly_b(p);
    LEAVE();
}

unsigned ap_bot_b(APGame *g);
unsigned ap_bot(APGame *g)
{
    ENTER(18);
    unsigned r = ap_bot_b(g);
    LEAVE();
    return r;
}

void ap_load_mission_b(APGame *g, int32_t mission);
void ap_load_mission(APGame *g, int32_t mission)
{
    ENTER(19);
    ap_load_mission_b(g, mission);
    LEAVE();
}
void ap_new_game_b(APGame *g, uint32_t seed, int32_t mission);
void ap_new_game(APGame *g, uint32_t seed, int32_t mission)
{
    ENTER(19);
    ap_new_game_b(g, seed, mission);
    LEAVE();
}
int32_t ap_next_b(APGame *g);
int32_t ap_next(APGame *g)
{
    ENTER(19);
    int32_t r = ap_next_b(g);
    LEAVE();
    return r;
}
void mission_update_b(APGame *g);
void mission_update(APGame *g)
{
    ENTER(19);
    mission_update_b(g);
    LEAVE();
}
int32_t ap_objective_pos_b(const APGame *g, fix *x, fix *z);
int32_t ap_objective_pos(const APGame *g, fix *x, fix *z)
{
    ENTER(23);
    int32_t r = ap_objective_pos_b(g, x, z);
    LEAVE();
    return r;
}
void ap_objective_text_b(const APGame *g, char *buf);
void ap_objective_text(const APGame *g, char *buf)
{
    ENTER(23);
    ap_objective_text_b(g, buf);
    LEAVE();
}
uint32_t ap_state_hash_b(const APGame *g);
uint32_t ap_state_hash(const APGame *g)
{
    ENTER(23);
    uint32_t r = ap_state_hash_b(g);
    LEAVE();
    return r;
}
void move_ground_b(APGame *g);
void move_ground(APGame *g)
{
    ENTER(23);
    move_ground_b(g);
    LEAVE();
}
void ap_tick_b(APGame *g, unsigned in);
void ap_tick(APGame *g, unsigned in)
{
    ENTER(23);
    ap_tick_b(g, in);
    LEAVE();
}
