/* Regenerate the two-controller emulator regression route by replaying legal
 * shots on the same simulation as the ROM. This utility is host-only.
 * Each saved event tick is zero based, measured after the launch frame. */
#include <stdint.h>
#include <stdio.h>
#include "rb_sim.h"
#define W rb_world

typedef struct { int angle, power, brake; } Shot;
typedef struct {
    unsigned flags;
    unsigned ticks;
    unsigned char at[RB_WATCHDOG_TICKS+1];
} Trace;
/* Curated equal-turn match. Each entry is angle, power, brake tick.
 * A negative brake tick leaves the shot unbraked. */
static const Shot route[] = {
    {6,1,40}, {28,2,-1}, {60,2,-1}, {41,2,64}, {31,0,-1},
    {56,2,52}, {54,2,52}, {19,2,-1}, {29,2,40}, {7,1,10}
};
static void play(Shot s, Trace *t) {
    W.rats[W.active].angle = (uint8_t)s.angle;
    W.rats[W.active].power = (uint8_t)s.power;
    rb_launch();
    t->flags = t->ticks = 0;
    while (!W.settled) {
        rb_step(W.tick == s.brake);
        t->at[t->ticks++] = W.events;
        t->flags |= W.events;
    }
    rb_resolve();
    t->flags |= W.events;
}

int main(void) {
    Trace t;
    unsigned powers = 0, observed = 0;
    rb_init(0);
    puts("{\"turns\":[");
    for (unsigned turn = 0; turn < sizeof route / sizeof route[0]; ++turn) {
        Shot shot = route[turn];
        unsigned player = W.active + 1;
        play(shot,&t);
        printf("%s{\"player\":%u,\"angle\":%d,\"power\":%d,\"brake\":%d,"
            "\"ticks\":%u,\"events\":[",turn ? ",\n" : "",
            player,shot.angle,shot.power,shot.brake,t.ticks);
        int first = 1;
        for (unsigned i=0;i<t.ticks;++i) {
            if (!t.at[i]) continue;
            printf("%s{\"tick\":%u,\"flags\":%u}",first ? "" : ",",i,t.at[i]);
            first=0;
        }
        printf("],\"resolveFlags\":%u,\"bank\":[%u,%u],\"bag\":[%u,%u],\"checksum\":\"%04X\"}",
            W.events,W.rats[0].bank,W.rats[1].bank,W.rats[0].bag,W.rats[1].bag,
            (unsigned)rb_checksum());
        powers |= 1u<<shot.power; observed |= t.flags;
        if (W.winner != RB_NONE) {
            printf("\n],\"winner\":%u}\n",W.winner+1);
            if ((observed & (RB_EV_STEAL|RB_EV_DRAIN|RB_EV_BANK|RB_EV_PICKUP|RB_EV_BRAKE))
                != (RB_EV_STEAL|RB_EV_DRAIN|RB_EV_BANK|RB_EV_PICKUP|RB_EV_BRAKE) || powers != 7)
                return 1;
            return 0;
        }
    }
    return 1;
}
