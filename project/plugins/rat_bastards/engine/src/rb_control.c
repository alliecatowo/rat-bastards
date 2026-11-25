#ifdef __SDCC
#pragma bank 255
#endif
#include <string.h>
#include "rb_control.h"

RBUI rb_ui;
#define ACTIONS (RB_A | RB_B | RB_START)
#define QUICK_TICKS 480
#define FEEDBACK_TICKS 18

static void menu(uint8_t mode) {
    rb_ui.mode = mode;
    rb_ui.menu = 0;
}
static void start_match(uint8_t starter) {
    rb_init(starter);
    menu(RB_HANDOFF);
    rb_ui.clock = QUICK_TICKS;
    rb_ui.repeat = rb_ui.delay = 0;
    rb_ui.cue = RB_CUE_READY;
}
void rb_boot(void) RB_BANKED {
    memset(&rb_ui, 0, sizeof(rb_ui));
    rb_ui.mode = RB_TITLE;
    rb_ui.music = rb_ui.sfx = 1;
}
static void gate(uint8_t destination) {
    rb_ui.mode = RB_GATE;
    rb_ui.gate_to = destination;
    rb_ui.repeat = 0;
}
static void select_row(uint8_t edge, uint8_t count) {
    if (edge & RB_UP)
        rb_ui.menu = rb_ui.menu ? rb_ui.menu - 1 : count - 1;
    if (edge & RB_DOWN)
        rb_ui.menu = rb_ui.menu + 1 == count ? 0 : rb_ui.menu + 1;
}
static void aim(uint8_t held, uint8_t edge) {
    RBRat *r = &rb_world.rats[rb_world.active];
    uint8_t rotation = held & (RB_LEFT | RB_RIGHT);
    uint8_t step = 0;
    if (!rotation || rotation == (RB_LEFT | RB_RIGHT))
        rb_ui.repeat = 0;
    else if ((edge & rotation) || !rb_ui.repeat) {
        step = 1;
        rb_ui.repeat = 12;
    } else if (!--rb_ui.repeat) {
        step = 1;
        rb_ui.repeat = 3;
    }
    if (step)
        r->angle = (r->angle + (rotation == RB_RIGHT ? 1 : 63)) & 63;
    if ((edge & RB_UP) && r->power < 2)
        ++r->power;
    if ((edge & RB_DOWN) && r->power)
        --r->power;
    if (rb_ui.quick && rb_ui.clock) {
        --rb_ui.clock;
        if (rb_ui.clock == 180 || rb_ui.clock == 120 || rb_ui.clock == 60)
            rb_ui.cue = RB_CUE_WARN;
    }
    if ((edge & RB_A) || (rb_ui.quick && !rb_ui.clock)) {
        rb_launch();
        rb_ui.events = rb_world.events;
        rb_ui.mode = RB_SHOT;
    }
}
void rb_input(uint8_t held) RB_BANKED {
    uint8_t edge = held & (uint8_t)~rb_ui.held;
    rb_ui.held = held;
    rb_ui.events = 0;
    rb_ui.cue = RB_CUE_NONE;
    if ((rb_ui.mode == RB_AIM || rb_ui.mode == RB_SHOT) && (edge & RB_START)) {
        rb_ui.return_to = rb_ui.mode;
        menu(RB_PAUSE);
        return;
    }
    switch (rb_ui.mode) {
    case RB_TITLE:
        if ((held & (RB_SELECT | RB_START)) == (RB_SELECT | RB_START)) {
            menu(RB_DIAGNOSTIC);
            break;
        }
        select_row(edge, 3);
        if (edge & RB_A) {
            if (rb_ui.menu == 0)
                start_match(0);
            else
                menu(rb_ui.menu == 1 ? RB_HOW1 : RB_OPTIONS);
        }
        break;
    case RB_HOW1:
    case RB_HOW2:
        if (edge & (RB_A | RB_RIGHT))
            menu(rb_ui.mode == RB_HOW1 ? RB_HOW2 : RB_TITLE);
        else if (edge & (RB_B | RB_LEFT))
            menu(rb_ui.mode == RB_HOW2 ? RB_HOW1 : RB_TITLE);
        break;
    case RB_OPTIONS:
        select_row(edge, 3);
        if (edge & RB_B)
            menu(RB_TITLE);
        else if (edge & (RB_LEFT | RB_RIGHT | RB_A)) {
            if (!rb_ui.menu)
                rb_ui.quick ^= 1;
            else if (rb_ui.menu == 1)
                rb_ui.music ^= 1;
            else
                rb_ui.sfx ^= 1;
        }
        break;
    case RB_HANDOFF:
        if (edge & RB_A) {
            rb_ui.clock = QUICK_TICKS;
            gate(RB_AIM);
        }
        break;
    case RB_GATE:
        if (!(held & ACTIONS))
            rb_ui.mode = rb_ui.gate_to;
        break;
    case RB_AIM:
        aim(held, edge);
        break;
    case RB_SHOT:
        if (rb_step(edge & RB_B))
            rb_ui.mode = RB_RESOLVE;
        rb_ui.events = rb_world.events;
        break;
    case RB_RESOLVE:
        rb_resolve();
        rb_ui.events = rb_world.events;
        rb_ui.delay = FEEDBACK_TICKS;
        rb_ui.mode = rb_world.spawn_fault ? RB_FAULT : RB_FEEDBACK;
        break;
    case RB_FEEDBACK:
        if (--rb_ui.delay == 0) {
            if (rb_world.winner != RB_NONE) {
                menu(RB_RESULTS);
                rb_ui.cue = RB_CUE_WIN;
            } else {
                rb_ui.mode = RB_HANDOFF;
                rb_ui.cue = RB_CUE_READY;
            }
        }
        break;
    case RB_RESULTS:
        select_row(edge, 2);
        if (edge & RB_A) {
            if (!rb_ui.menu)
                start_match(rb_world.starter ^ 1);
            else
                menu(RB_TITLE);
        }
        break;
    case RB_PAUSE:
        select_row(edge, 3);
        if ((edge & (RB_B | RB_START)) || ((edge & RB_A) && !rb_ui.menu))
            gate(rb_ui.return_to);
        else if (edge & RB_A) {
            rb_ui.confirm = rb_ui.menu;
            menu(RB_CONFIRM);
        }
        break;
    case RB_CONFIRM:
        select_row(edge, 2);
        if ((edge & RB_B) || ((edge & RB_A) && !rb_ui.menu))
            menu(RB_PAUSE);
        else if (edge & RB_A) {
            if (rb_ui.confirm == 1)
                start_match(rb_world.starter);
            else
                menu(RB_TITLE);
        }
        break;
    case RB_DIAGNOSTIC:
    case RB_FAULT:
        if (edge & RB_B)
            menu(RB_TITLE);
        break;
    }
}
