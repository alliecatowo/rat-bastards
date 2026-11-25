#ifndef RB_SIM_H
#define RB_SIM_H
#include <stdint.h>
#include "rb_config.h"
#include "rb_board.h"
#ifdef __SDCC
#include <gbdk/platform.h>
#define RB_BANKED BANKED
#else
#define RB_BANKED
#endif

enum {
    RB_EV_LAUNCH = 1, RB_EV_WALL = 2, RB_EV_HIT = 4, RB_EV_STEAL = 8,
    RB_EV_PICKUP = 16, RB_EV_BANK = 32, RB_EV_DRAIN = 64, RB_EV_BRAKE = 128
};
typedef struct {
    int16_t x, y, vx, vy;
    uint16_t bank;
    uint8_t bag, fallen, angle, power;
} RBRat;
typedef struct { uint8_t x, y, live; } RBPickup;
typedef struct {
    RBRat rats[RB_MAX_RATS];
    RBPickup pickups[RB_SLOTS];
    uint16_t round;
    uint8_t count, starter, active, turn, winner;
    uint8_t tick, brake_used, brake_left, stolen_mask, rest, watchdog, cursor;
    uint8_t contact_mask, settled, resolved, spawn_fault;
    uint8_t target_reached, tie;
    /* Presentation/accounting for the latest call. Masks use stable rat IDs. */
    uint8_t events, bank_mask, drain_mask, pickup_mask, victim, created, discarded;
} RBWorld;
extern RBWorld rb_world;
/* Snapshot retained on a watchdog trip, before any velocity is zeroed. */
extern RBWorld rb_watchdog_state;

void rb_init(uint8_t starter) RB_BANKED;
void rb_launch(void) RB_BANKED;
uint8_t rb_step(uint8_t brake_edge) RB_BANKED;
void rb_resolve(void) RB_BANKED;
void rb_refill(void) RB_BANKED;
uint8_t rb_spawn_clear(uint8_t x, uint8_t y) RB_BANKED;
/* Ray stops at the first static surface or another rat. Return 1 for a rat.
   Points are arena-local pixel centers. Consumers can cache until aim changes. */
uint8_t rb_guide(uint8_t *end_x, uint8_t *end_y) RB_BANKED;
uint16_t rb_checksum(void) RB_BANKED;
#endif
