#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "rb_sim.h"
#include "rb_diagnostic.h"
#include "rb_control.h"

/* Staged snapshots exercise rare contacts without changing the game rules.
 * All movement, awards, banking and cleanup run in the cartridge modules. */
#define W rb_world
#define UNIT 64
#define CHECK(expr) do { if (!(expr)) { \
    fprintf(stderr, "%s:%d: %s failed in %s\n", __FILE__, __LINE__, #expr, __func__); \
    exit(1); } } while (0)

static void rat(unsigned i, int x, int y, int vx, int vy) {
    W.rats[i].x = (int16_t)(x * UNIT);
    W.rats[i].y = (int16_t)(y * UNIT);
    W.rats[i].vx = (int16_t)vx;
    W.rats[i].vy = (int16_t)vy;
    W.rats[i].fallen = 0;
}

static void food(unsigned i, int x, int y) {
    W.pickups[i].x = (uint8_t)x;
    W.pickups[i].y = (uint8_t)y;
    W.pickups[i].live = 1;
}

static unsigned loose(void) {
    unsigned n = 0;
    for (unsigned i = 0; i < 4; ++i) n += W.pickups[i].live != 0;
    return n;
}

static unsigned total(void) {
    unsigned n = loose();
    for (unsigned i = 0; i < W.count; ++i) n += W.rats[i].bag + W.rats[i].bank;
    return n;
}

static void clear_food(void) {
    for (unsigned i = 0; i < 4; ++i) W.pickups[i].live = 0;
}

/* A live shot with an explicit state at the next tick boundary. */
static void scenario(void) {
    rb_init(0);
    rb_launch();
    clear_food();
    rat(0, 40, 32, 0, 0);
    rat(1, 120, 32, 0, 0);
}

static void finish(void) {
    unsigned n = 0;
    while (!rb_step(0)) CHECK(++n <= 241);
    CHECK(!W.watchdog);
}

static void s01(void) {
    uint16_t trace[242], end = 0;
    unsigned length = 0;
    for (unsigned run = 0; run < 2; ++run) {
        rb_init(0);
        W.rats[0].angle = 57;
        W.rats[0].power = 2;
        rb_launch();
        unsigned step = 0;
        for (;;) {
            int settled = rb_step(step == 16);
            CHECK(step < 242);
            if (!run) trace[step] = rb_checksum();
            else CHECK(trace[step] == rb_checksum());
            ++step;
            if (settled) break;
        }
        rb_resolve();
        if (!run) { length = step; end = rb_checksum(); }
        else { CHECK(step == length); CHECK(rb_checksum() == end); }
    }
}

static void s02(void) {
    scenario();
    rat(0, 80, 104, 0, 0);
    rat(1, 136, 64, 0, 0);
    W.rats[0].bag = 2;
    W.rats[0].bank = 3;
    W.rats[1].bag = 1;
    food(0, 136, 64);
    unsigned initial = total();
    finish();
    CHECK(W.rats[0].fallen && W.rats[0].bag == 0 && W.rats[0].bank == 3);
    CHECK(W.rats[1].bag == 2 && loose() == 0 && total() == initial - 2);
    rb_resolve();
    CHECK(loose() == 4 && W.rats[1].bank == 2 && W.rats[1].bag == 0);
    CHECK(total() == initial - 2 + 4);
}

static long long energy(void) {
    long long e = 0;
    for (unsigned i = 0; i < W.count; ++i) {
        long long x = W.rats[i].vx, y = W.rats[i].vy;
        e += x * x + y * y;
    }
    return e;
}

static int clamp_i(int x, int lo, int hi) {
    return x < lo ? lo : x > hi ? hi : x;
}

/* Independent geometry oracle in full fixed-point precision. */
static void check_geometry(void) {
    for (unsigned i = 0; i < W.count; ++i) {
        if (W.rats[i].fallen) continue;
        int x = W.rats[i].x, y = W.rats[i].y;
        CHECK(x >= 13 * UNIT && x <= 147 * UNIT);
        CHECK(y >= 13 * UNIT && y <= 115 * UNIT);
        int dx = x - clamp_i(x, 72 * UNIT, 88 * UNIT);
        int dy = y - clamp_i(y, 48 * UNIT, 80 * UNIT);
        CHECK((long long)dx*dx + (long long)dy*dy >= (5*UNIT)*(5*UNIT));
    }
}

static void s03(void) {
    /* All directions, from near the outer corner and from the board corner. */
    for (unsigned k = 0; k < 2; ++k) for (unsigned a = 0; a < 64; ++a) {
        scenario();
        rat(0, k ? 67 : 15, k ? 45 : 15, 0, 0);
        W.rats[1].fallen = 1;
        W.rats[0].angle = (uint8_t)a;
        W.rats[0].power = 2;
        rb_launch();
        long long before = energy();
        int done;
        do {
            done = rb_step(0);
            check_geometry();
            CHECK(energy() <= before);
            before = energy();
        } while (!done);
        CHECK(!W.watchdog);
    }
}

static long long rat_dist2(unsigned a, unsigned b) {
    long long x = W.rats[a].x - W.rats[b].x, y = W.rats[a].y - W.rats[b].y;
    return x*x + y*y;
}

static void s04(void) {
    /* Head-on, glancing, exact overlap, then four touching near a wall. */
    for (unsigned kind = 0; kind < 4; ++kind) {
        scenario();
        rat(0, 30, 30, 144, 0);
        rat(1, kind == 2 ? 30 : 40, kind == 1 ? 35 : 30, -40, 0);
        if (kind == 3) {
            W.count = 4;
            rat(0, 14, 16, 140, 30);
            rat(1, 20, 17, -90, 15);
            rat(2, 27, 18, -120, 0);
            rat(3, 33, 18, -144, 25);
        }
        int done = 0;
        unsigned hits = 0, n = 0;
        while (!done) {
            done = rb_step(0);
            if (W.events & RB_EV_HIT) ++hits;
            check_geometry();
            CHECK(++n <= 241);
        }
        if (kind < 2) CHECK(hits > 0);
        CHECK(!W.watchdog);
        for (unsigned i = 0; i < W.count; ++i)
            for (unsigned j = i+1; j < W.count; ++j)
                if (!W.rats[i].fallen && !W.rats[j].fallen)
                    CHECK(rat_dist2(i,j) >= (10*UNIT - 2)*(10*UNIT - 2));
    }
}

/* Recreate a prior pair's separated approach within a continuing shot. */
static void reapproach(void) {
    rat(0, 35, 32, 0, 0);
    rat(1, 65, 32, 0, 0);
    rb_step(0);
    rat(0, 40, 32, 100, 0);
    rat(1, 50, 32, 0, 0);
    rb_step(0);
}

static void s05(void) {
    scenario();
    W.count = 3;
    W.rats[1].bag = 2;
    W.rats[2].bag = 2;
    rat(2, 100, 35, 0, 0);
    reapproach();
    CHECK(W.rats[0].bag == 1 && W.rats[1].bag == 1);
    reapproach();
    CHECK(W.rats[0].bag == 1 && W.rats[1].bag == 1 && W.rats[1].vx > 0);
    rat(0, 90, 35, 100, 0);
    rat(2, 100, 35, 0, 0);
    rb_step(0);
    CHECK(W.rats[0].bag == 2 && W.rats[2].bag == 1);
    /* Two rival contacts in one substep compete for a single vacant slot.
     * Pair (0,1) is solved before (1,2); the cyclic theft winner is 2. */
    scenario();
    W.count = 3; W.active = 1;
    rat(0, 40, 32, 100, 0);
    rat(1, 50, 32, 0, 0);
    rat(2, 60, 32, -100, 0);
    W.rats[0].bag = W.rats[2].bag = 1;
    W.rats[1].bag = 2;
    rb_step(0);
    CHECK(W.rats[1].bag == 3 && W.rats[2].bag == 0 && W.rats[0].bag == 1);
}

static void s06(void) {
    scenario();
    W.count = 3;
    rat(0, 15, 20, 0, 0);
    rat(1, 40, 34, 100, 0);
    rat(2, 50, 34, 0, 0);
    W.rats[2].bag = 2;
    rb_step(0);
    CHECK(W.rats[2].vx > 0 && W.rats[2].bag == 2 && !W.rats[1].bag);
    scenario();
    rat(1, 48, 32, 0, 0);
    W.rats[1].bag = 2;
    rb_step(0);
    CHECK(!W.rats[0].bag && W.rats[1].bag == 2 && !W.stolen_mask);
    /* A moving victim may create a genuine closing hit on the stopped thief. */
    rat(1, 70, 32, 0, 0);
    rb_step(0);
    rat(0, 40, 32, 0, 0);
    rat(1, 50, 32, -96, 0);
    rb_step(0);
    CHECK(W.rats[0].bag == 1 && W.rats[1].bag == 1);
}

static void s07(void) {
    scenario();
    W.rats[0].bag = 3;
    W.rats[1].bag = 2;
    food(0, 36, 32);
    reapproach();
    CHECK(W.rats[0].bag == 3 && W.rats[1].bag == 2 && W.pickups[0].live);
    CHECK(W.rats[1].vx > 0 && !W.stolen_mask);
}

static void s08(void) {
    /* Exact tie uses active order; moving the pickup one pixel uses proximity. */
    for (unsigned k = 0; k < 3; ++k) {
        scenario();
        W.active = (uint8_t)(k != 0);
        rat(0, 34, 32, 0, 0);
        rat(1, 46, 32, 0, 0);
        food(0, k == 2 ? 39 : 40, 32);
        rb_step(0);
        CHECK(W.rats[k == 1 ? 1 : 0].bag == 1 && !W.pickups[0].live);
        CHECK(total() == 1);
    }
    scenario();
    reapproach();
    CHECK(!W.stolen_mask);
    rat(0, 35, 32, 0, 0);
    rat(1, 65, 32, 0, 0);
    food(0, 65, 32);
    rb_step(0);
    CHECK(W.rats[1].bag == 1);
    reapproach();
    CHECK(W.rats[0].bag == 1 && W.rats[1].bag == 0);
    /* Ascending pickup slots and exact eight-pixel capture boundary. */
    scenario();
    W.rats[0].bag = 2;
    food(0, 48, 32);
    food(1, 40, 32);
    rb_step(0);
    CHECK(W.rats[0].bag == 3 && !W.pickups[0].live && W.pickups[1].live);
    scenario();
    food(0, 48, 32);
    --W.rats[0].x;
    rb_step(0);
    CHECK(!W.rats[0].bag && W.pickups[0].live);
}

static void s09(void) {
    scenario();
    rat(0, 24, 64, 135, 0);
    rat(1, 136, 64, 0, 0);
    W.rats[0].bag = 2;
    W.rats[1].bag = 1;
    for (unsigned i = 0; i < 8; ++i) {
        CHECK(!rb_step(0));
        CHECK(!W.rats[0].bank && !W.rats[1].bank);
    }
    finish();
    CHECK(!W.rats[0].bank && !W.rats[1].bank);
    rb_resolve();
    CHECK(W.rats[1].bank == 1 && W.rats[1].bag == 0);
    /* Left/top inclusive, right/bottom exclusive; wrong den never banks. */
    for (unsigned c = 0; c < 5; ++c) {
        scenario();
        rat(0, c == 4 ? 136 : 24, c == 2 ? 80 : 48, 0, 0);
        if (c == 1) W.rats[0].x = 36*UNIT;
        if (c == 3) W.rats[0].x = 36*UNIT-1;
        W.rats[0].bag = 2;
        finish();
        int16_t x = W.rats[0].x, y = W.rats[0].y;
        rb_resolve();
        CHECK(W.rats[0].bank == ((c == 0 || c == 3) ? 2 : 0));
        CHECK(W.rats[0].x == x && W.rats[0].y == y);
    }
}

static void s10(void) {
    scenario();
    W.turn = 1;
    W.active = 1;
    rat(0, 24, 64, 0, 0);
    rat(1, 136, 64, 0, 0);
    W.rats[0].bag = 1; W.rats[0].bank = 5;
    W.rats[1].bag = 2; W.rats[1].bank = 5;
    finish();
    rb_resolve();
    CHECK(W.rats[0].bank == 6 && W.rats[1].bank == 7 && W.winner == 1);
}

static void s11(void) {
    scenario();
    rat(0, 70, 104, 120, 0);
    rat(1, 80, 104, 0, 0);
    W.rats[1].bag = 3; W.rats[1].bank = 4;
    rb_step(0);
    CHECK((W.events & (RB_EV_STEAL | RB_EV_DRAIN)) == (RB_EV_STEAL | RB_EV_DRAIN));
    CHECK(W.rats[0].bag == 1 && W.rats[1].fallen);
    CHECK(W.rats[1].bank == 4 && W.rats[1].bag == 0 && W.discarded == 2);
    finish();
    rb_resolve();
    CHECK(W.active == 1 && !W.rats[1].fallen && !W.rats[1].bag);
    CHECK(W.rats[1].bank == 4 && W.rats[1].vx == 0 && W.rats[1].vy == 0);
}

static void s12(void) {
    scenario();
    W.rats[0].fallen = 1;
    rat(1, 24, 64, 0, 0);
    finish();
    rb_resolve();
    CHECK(W.rats[0].x == 24*UNIT && W.rats[0].y == 48*UNIT);
    CHECK(W.rats[1].x == 24*UNIT && W.rats[1].y == 64*UNIT);
    scenario();
    W.rats[0].fallen = 1;
    rat(1, 24, 64, 0, 0);
    food(0, 24, 48);
    food(1, 24, 80);
    food(2, 40, 64);
    finish();
    /* Independently rank all legal manufactured fallback centers. */
    int found = 0, best = 32767, bx = 0, by = 0;
    for (int y = 4; y < 128; y += 8) for (int x = 4; x < 160; x += 8) {
        int d = (x - 24)*(x - 24) + (y - 64)*(y - 64);
        if (rb_spawn_clear((uint8_t)x, (uint8_t)y) && d < best) {
            found = 1; best = d; bx = x; by = y;
        }
    }
    CHECK(found);
    rb_resolve();
    CHECK(!W.spawn_fault && W.rats[0].x == bx*UNIT && W.rats[0].y == by*UNIT);
    CHECK(!W.rats[0].bag && !W.rats[1].bag && W.rats[1].x == 24*UNIT);
    CHECK(W.pickups[0].live && W.pickups[1].live && W.pickups[2].live);

    scenario();
    W.rats[0].fallen = W.rats[1].fallen = 1;
    food(0, 24, 64); food(1, 24, 48);
    food(2, 136, 64); food(3, 136, 48);
    finish();
    rb_resolve();
    CHECK(!W.spawn_fault && !W.rats[0].fallen && !W.rats[1].fallen);
    CHECK(W.rats[0].x == 24*UNIT && W.rats[0].y == 80*UNIT);
    CHECK(W.rats[1].x == 136*UNIT && W.rats[1].y == 80*UNIT);
    CHECK(!W.rats[0].bag && !W.rats[1].bag && loose() == 4);

    /* The extended fixture capacity aliases IDs 0 and 2 to the same home.
     * With ID 1 due next, ID 2 must get the preferred location first. */
    scenario();
    W.count = 4;
    rat(3, 115, 82, 0, 0);
    W.rats[0].fallen = W.rats[2].fallen = 1;
    finish();
    rb_resolve();
    CHECK(!W.spawn_fault && W.rats[2].x == 24*UNIT && W.rats[2].y == 64*UNIT);
    CHECK(W.rats[0].x == 24*UNIT && W.rats[0].y == 48*UNIT);
}

static void s13(void) {
    rb_init(0);
    CHECK(loose() == 4 && W.cursor == 4);
    for (unsigned k = 0; k < 3; ++k) rb_refill();
    CHECK(loose() == 4 && W.cursor == 4);
    clear_food();
    W.cursor = 0;
    rat(0, 60, 36, 0, 0);
    rb_refill();
    CHECK(loose() == 4 && W.cursor == 5);
    for (unsigned i = 0; i < 4; ++i)
        CHECK(W.pickups[i].x != 60 || W.pickups[i].y != 36);
    /* Occupy both pairs of neighboring pads (0,6) and (2,7).
     * Two additional blockers park on pads 1 and 3. */
    clear_food();
    W.count = 4;
    W.cursor = 3;
    rat(0, 64, 32, 0, 0);
    rat(1, 96, 32, 0, 0);
    rat(2, 100, 92, 0, 0);
    rat(3, 60, 92, 0, 0);
    rb_refill();
    CHECK(loose() == 2 && W.cursor == 3);
    rb_refill();
    CHECK(loose() == 2 && W.cursor == 3 && !W.created);
    rat(0, 24, 64, 0, 0); rat(1, 136, 64, 0, 0);
    rb_refill();
    CHECK(loose() == 4 && W.created == 2);
}

static void s15(void) {
    for (unsigned fallen = 0; fallen < 2; ++fallen) {
        scenario();
        rat(0, fallen ? 80 : 22, fallen ? 104 : 32, 0, 0);
        rat(1, 115, 40, 100, 0);
        for (unsigned k = 0; k < 8; ++k) CHECK(!rb_step(k == 1 && fallen));
        CHECK(W.rats[0].fallen == fallen && W.rats[1].vx > 0);
        if (fallen) CHECK(!W.brake_used);
        finish();
        rb_resolve();
        CHECK(W.active == 1 && !W.rats[0].fallen && !W.spawn_fault);
    }
}

static void quiet_turn(void) {
    rb_launch();
    W.rats[W.active].vx = W.rats[W.active].vy = 0;
    finish();
    rb_resolve();
}

static void s16(void) {
    rb_init(0);
    W.rats[0].bank = 5;
    W.rats[0].bag = 1;
    quiet_turn();
    CHECK(W.winner == RB_NONE && W.rats[0].bank == 6 && W.active == 1 && W.round == 1);
    CHECK(W.target_reached);
    W.rats[1].bank = 5;
    W.rats[1].bag = 1;
    quiet_turn();
    CHECK(W.winner == RB_NONE && W.tie && W.active == 0 && W.round == 2);
    W.rats[0].bag = 1;
    quiet_turn();
    CHECK(W.winner == RB_NONE && W.active == 1 && W.round == 2);
    quiet_turn();
    CHECK(W.winner == 0 && W.rats[0].bank == 7 && W.rats[1].bank == 6);
    uint16_t result = rb_checksum();
    rb_resolve();
    CHECK(rb_checksum() == result);
}

static uint32_t rng;
static uint32_t next_random(void) {
    /* xorshift32; fixed, nonzero seed and width. */
    rng ^= rng << 13;
    rng ^= rng >> 17;
    rng ^= rng << 5;
    return rng;
}

static void stress(void) {
    rng = UINT32_C(0x52415453);
    unsigned contacts = 0, walls = 0;
    for (unsigned round = 0; round < 160; ++round) {
        scenario();
        W.count = 4;
        /* Series of near-grazing chains with legal initial centers. */
        int x = 32 + (int)(next_random() % 24);
        int y = 22 + (int)(next_random() % 13);
        for (unsigned j = 0; j < W.count; ++j) {
            rat(j, x + (int)(10*j), y + (int)(next_random()%7),
                (int)(next_random()%241) - 120, (int)(next_random()%181) - 90);
            W.rats[j].bag = (uint8_t)(next_random() % 4);
        }
        unsigned expected = total(), t = 0;
        int done;
        do {
            long long before = energy();
            done = rb_step(0);
            CHECK(energy() <= before);
            CHECK(++t <= 241);
            contacts += !!(W.events & RB_EV_HIT);
            walls += !!(W.events & RB_EV_WALL);
            expected -= W.discarded;
            CHECK(total() == expected && !W.watchdog);
            check_geometry();
            for (unsigned i = 0; i < W.count; ++i) CHECK(W.rats[i].bag <= 3);
        } while (!done);
    }
    CHECK(contacts > 100 && walls > 100);
    printf("stress seed=52415453 shots=160 impact_ticks=%u wall_ticks=%u\n", contacts, walls);
}

static void validate_board(void) {
    static const uint8_t dens[][4] = {
        {RB_DEN1_L,RB_DEN1_T,RB_DEN1_R,RB_DEN1_B},
        {RB_DEN2_L,RB_DEN2_T,RB_DEN2_R,RB_DEN2_B}
    };
    static const uint8_t spawns[2][4][2] = {
        {{24,64},{24,48},{24,80},{40,64}},
        {{136,64},{136,48},{136,80},{120,64}}
    };
    static const uint8_t pads[8][2] = {
        {60,36},{100,92},{100,36},{60,92},{52,60},{108,60},{68,28},{92,28}
    };
    rb_init(0);
    /* Rotate the production cursor one pad at a time against an empty board,
     * checking that all authored pads map to clear static geometry. */
    for (unsigned p = 0; p < RB_PADS; ++p) {
        clear_food();
        W.cursor = (uint8_t)p;
        rb_refill();
        CHECK(W.pickups[0].live && W.pickups[0].x == pads[p][0] && W.pickups[0].y == pads[p][1]);
    }
    clear_food();
    W.rats[0].fallen = W.rats[1].fallen = 1;
    for (unsigned i = 0; i < 2; ++i) {
        const uint8_t *d = dens[i];
        CHECK(d[0] >= RB_WALL_L && d[1] >= RB_WALL_T && d[2] <= RB_WALL_R && d[3] <= RB_WALL_B);
        CHECK(spawns[i][0][0] >= d[0] && spawns[i][0][0] < d[2]);
        CHECK(spawns[i][0][1] >= d[1] && spawns[i][0][1] < d[3]);
        for (unsigned j = 0; j < 4; ++j)
            CHECK(rb_spawn_clear(spawns[i][j][0], spawns[i][j][1]));
    }
    /* Greedy packing certificate. Every chosen pair is more than 20 pixels
     * apart. One rat (10px exclusion) or one pickup (8px exclusion) can
     * exclude at most one of these tile centers, regardless of its position.
     * Even at the last respawn there are at most 3 rats and 4 pickups. */
    int cx[320], cy[320];
    unsigned candidates = 0, legal = 0;
    for (int y = 4; y < 128; y += 8) for (int x = 4; x < 160; x += 8) {
        if (!rb_spawn_clear((uint8_t)x,(uint8_t)y)) continue;
        ++legal;
        unsigned n;
        for (n = 0; n < candidates; ++n) {
            int dx = x - cx[n], dy = y - cy[n];
            if (dx*dx + dy*dy <= 400) break;
        }
        if (n == candidates) { cx[n] = x; cy[n] = y; ++candidates; }
    }
    CHECK(candidates > RB_MAX_RATS - 1 + RB_SLOTS);
    printf("board: %u legal static tile centers; %u mutually separated centers; "
        "at most %u covered by dynamic objects\n", legal, candidates, RB_MAX_RATS-1+RB_SLOTS);
}

static void held(uint8_t buttons, unsigned n) {
    while (n--) rb_input(buttons);
}
static void tap(uint8_t buttons) {
    rb_input(buttons); rb_input(0);
}
static void enter_aim(void) {
    tap(RB_A);
    CHECK(rb_ui.mode == RB_HANDOFF);
    tap(RB_A);
    CHECK(rb_ui.mode == RB_AIM);
}

static void until_mode(uint8_t mode, uint8_t buttons) {
    for (unsigned i = 0; i < 320; ++i) {
        if (rb_ui.mode == mode) return;
        rb_input(buttons);
    }
    CHECK(rb_ui.mode == mode);
}

static void s14(void) {
    rb_boot();
    held(RB_A, 16);
    CHECK(rb_ui.mode == RB_HANDOFF);
    rb_input(0);
    held(RB_A | RB_B, 12);
    CHECK(rb_ui.mode == RB_GATE);
    held(RB_B, 4);
    CHECK(rb_ui.mode == RB_GATE);
    rb_input(0);
    CHECK(rb_ui.mode == RB_AIM);
    held(RB_A | RB_B, 4);
    CHECK(rb_ui.mode == RB_SHOT && !W.brake_used && W.tick == 3);
    rb_input(0);
    rb_input(RB_B);
    CHECK(W.brake_used && W.brake_left == RB_BRAKE_TICKS-1 && (W.events & RB_EV_BRAKE));
    for (unsigned k = 1; k <= RB_BRAKE_TICKS; ++k) {
        rb_input(k == 2 ? 0 : RB_B);
        CHECK(!(W.events & RB_EV_BRAKE));
        CHECK(W.brake_left == (k < RB_BRAKE_TICKS ? RB_BRAKE_TICKS-k-1 : 0));
    }
    until_mode(RB_HANDOFF, RB_A | RB_B);
    held(RB_A | RB_B, 9);
    CHECK(rb_ui.mode == RB_HANDOFF && W.active == 1);
    rb_input(0);
    rb_input(RB_A);
    rb_input(RB_START);
    CHECK(rb_ui.mode == RB_GATE);
    rb_input(0);
    CHECK(rb_ui.mode == RB_AIM);
}

static void s17(void) {
    rb_boot();
    /* Select Quick on the real menu. */
    tap(RB_DOWN); tap(RB_DOWN); tap(RB_A); tap(RB_A); tap(RB_B);
    CHECK(rb_ui.quick && rb_ui.mode == RB_TITLE);
    tap(RB_A);
    uint16_t ticks = rb_ui.clock;
    held(0, 600);
    CHECK(rb_ui.mode == RB_HANDOFF && rb_ui.clock == ticks);
    held(RB_A, 30);
    CHECK(rb_ui.mode == RB_GATE && rb_ui.clock == ticks);
    rb_input(0);
    CHECK(rb_ui.mode == RB_AIM && rb_ui.clock == ticks);
    held(0, 30);
    ticks = rb_ui.clock;
    uint16_t hash = rb_checksum();
    rb_input(RB_START);
    held(0, 600);
    CHECK(rb_ui.mode == RB_PAUSE && rb_ui.clock == ticks && rb_checksum() == hash);
    held(RB_A, 8);
    CHECK(rb_ui.mode == RB_GATE && rb_ui.clock == ticks);
    rb_input(0);
    CHECK(rb_ui.mode == RB_AIM);
    unsigned warnings = 0;
    for (unsigned k = 0; k < ticks; ++k) {
        rb_input(0);
        warnings += rb_ui.cue == RB_CUE_WARN;
    }
    CHECK(rb_ui.mode == RB_SHOT && warnings == 3);
    held(0, 8);
    hash = rb_checksum();
    uint8_t shot_ticks = W.tick;
    rb_input(RB_START);
    held(0, 80);
    CHECK(rb_ui.mode == RB_PAUSE && rb_checksum() == hash && W.tick == shot_ticks);
    held(RB_B, 8);
    CHECK(rb_ui.mode == RB_GATE);
    rb_input(0);
    CHECK(rb_ui.mode == RB_SHOT && !W.brake_used && W.tick == shot_ticks);
    rb_input(0);
    CHECK(W.tick == shot_ticks + 1 && !W.brake_used);
}

static void s18(void) {
    rb_boot(); rb_ui.quick = 1;
    enter_aim();
    W.rats[0].bank = 6; W.rats[1].bank = 3;
    /* Reach the results screen through the real controller. */
    W.turn = 1;
    rb_input(RB_A);
    until_mode(RB_RESULTS, 0);
    CHECK(W.winner == 0);
    W.contact_mask = 3; W.stolen_mask = 2; W.brake_used = 1; W.brake_left = 4;
    W.rats[0].bag = 3; W.rats[1].fallen = 1; W.cursor = 3;
    rb_input(RB_A);
    CHECK(rb_ui.mode == RB_HANDOFF && W.starter == 1 && W.active == 1 && rb_ui.quick);
    CHECK(W.round == 1 && W.turn == 0 && W.winner == RB_NONE && !W.tick);
    CHECK(!W.contact_mask && !W.stolen_mask && !W.brake_used && !W.brake_left);
    CHECK(!W.rest && !W.watchdog && !W.tie && !W.target_reached && !W.spawn_fault);
    CHECK(W.cursor == 4 && loose() == 4);
    for (unsigned i = 0; i < 2; ++i) {
        CHECK(!W.rats[i].fallen && !W.rats[i].bag && !W.rats[i].bank);
        CHECK(!W.rats[i].vx && !W.rats[i].vy && W.rats[i].power == 1);
    }
    held(RB_A, 15);
    CHECK(rb_ui.mode == RB_HANDOFF);
    rb_input(0); tap(RB_A);
    CHECK(rb_ui.mode == RB_AIM);
    /* Restart defaults to cancel. A second local confirmation resets the
     * current starter and preserves session options. */
    W.rats[0].bank = 4;
    tap(RB_START); tap(RB_DOWN); tap(RB_A);
    CHECK(rb_ui.mode == RB_CONFIRM && W.rats[0].bank == 4);
    tap(RB_A);
    CHECK(rb_ui.mode == RB_PAUSE && W.rats[0].bank == 4);
    tap(RB_DOWN); tap(RB_A); tap(RB_DOWN); tap(RB_A);
    CHECK(rb_ui.mode == RB_HANDOFF && W.starter == 1 && rb_ui.quick && !W.rats[0].bank);
}

static void geometry_and_recovery(void) {
    uint8_t x, y;
    scenario();
    rat(0, 24, 64, 0, 0);
    W.rats[0].angle = 0;
    CHECK(!rb_guide(&x,&y) && x >= 65 && x <= 67 && y == 64);
    rat(1, 44, 64, 0, 0);
    CHECK(rb_guide(&x,&y) && x >= 32 && x <= 34 && y == 64);

    /* An injected timeout checks the fallback path separately from the
     * zero-watchdog assertion on every naturally occurring fixture shot. */
    scenario();
    rat(0, 40, 32, 120, 0);
    W.tick = RB_WATCHDOG_TICKS-1;
    CHECK(rb_step(0) && W.settled && W.watchdog && W.tick == RB_WATCHDOG_TICKS);
    CHECK(rb_watchdog_state.tick == W.tick && rb_watchdog_state.rats[0].vx > 0);
    CHECK(!W.rats[0].vx && !W.rats[0].vy);
    rb_resolve();
    CHECK(W.resolved && W.active == 1);
    uint16_t settled = rb_checksum();
    rb_resolve();
    CHECK(rb_checksum() == settled);
}

static void replay_shot(int argc, char **argv) {
    /* RB1/home is a named exact initial snapshot (rb_init(0) in this
     * simulation version). Numeric fields are base 10. Brake tick is
     * zero-based; 255 means no brake. Print canonical settlement and
     * post-cleanup hashes so a report can identify either phase. */
    if (argc != 6 || strcmp(argv[2], "RB1/home")) {
        fputs("usage: tests/run.sh --shot RB1/home ANGLE POWER BRAKE_TICK\n", stderr);
        exit(2);
    }
    long v[3];
    for (unsigned k = 0; k < 3; ++k) {
        char *end;
        v[k] = strtol(argv[3+k], &end, 10);
        if (!*argv[3+k] || *end || v[k] < 0 || v[k] > (long[]){63,2,255}[k]) exit(2);
    }
    rb_init(0);
    W.rats[0].angle = (uint8_t)v[0]; W.rats[0].power = (uint8_t)v[1];
    rb_launch();
    while (!rb_step(W.tick == v[2])) {}
    printf("RB1/home angle=%ld power=%ld brake=%ld ticks=%u settled=%04X ",
        v[0],v[1],v[2],W.tick,(unsigned)rb_checksum());
    rb_resolve();
    printf("resolved=%04X\n",(unsigned)rb_checksum());
}

static void passthrough(const char *name, void (*test)(void)) {
    test(); printf("%s passed\n",name);
}

int main(int argc, char **argv) {
    if (argc > 1 && !strcmp(argv[1],"--shot")) { replay_shot(argc,argv); return 0; }
    if (argc > 1) return 2;
    passthrough("S01",s01); passthrough("S02",s02); passthrough("S03",s03);
    passthrough("S04",s04); passthrough("S05",s05); passthrough("S06",s06);
    passthrough("S07",s07); passthrough("S08",s08); passthrough("S09",s09);
    passthrough("S10",s10); passthrough("S11",s11); passthrough("S12",s12);
    passthrough("S13",s13); passthrough("S14",s14); passthrough("S15",s15);
    passthrough("S16",s16); passthrough("S17",s17); passthrough("S18",s18);
    validate_board();
    stress();
    passthrough("radius-aware guide and injected watchdog recovery",geometry_and_recovery);
    uint16_t hash = rb_diagnostic();
    CHECK(W.rats[0].bank == 1 && W.rats[1].bag == 1);
    CHECK(W.rats[1].x > 36 * UNIT && !W.watchdog);
    printf("native comparison fixture: %04X\n",(unsigned)hash);
    return 0;
}
