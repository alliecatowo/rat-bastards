#pragma bank 255
#include <gbdk/platform.h>
#include "input.h"
#include "actor.h"
#include "rb_control.h"
#include "rb_render.h"

void rat_bastards_init(void) BANKED {
    rb_boot();
    PLAYER.flags |= ACTOR_FLAG_HIDDEN;
    rb_draw_init();
}
void rat_bastards_update(void) BANKED {
    rb_input(joy);
    rb_audio_update();
    rb_draw();
}
