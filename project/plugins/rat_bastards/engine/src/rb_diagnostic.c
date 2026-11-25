#ifdef __SDCC
#pragma bank 255
#endif
#include "rb_diagnostic.h"

uint16_t rb_diagnostic(void) RB_BANKED {
    uint8_t i;
    rb_init(0);
    for (i = 0; i < RB_SLOTS; ++i) rb_world.pickups[i].live = 0;
    rb_world.rats[0].angle = 0;
    rb_world.rats[0].power = 0;
    rb_world.rats[1].x = 36 * RB_SCALE;
    rb_world.rats[1].y = 64 * RB_SCALE;
    rb_world.rats[1].bag = 2;
    rb_launch();
    while (!rb_step(rb_world.tick == 3u)) {}
    rb_resolve();
    return rb_checksum();
}
