#ifndef RB_CONTROL_H
#define RB_CONTROL_H
#include "rb_sim.h"

enum {
    RB_RIGHT = 1,
    RB_LEFT = 2,
    RB_UP = 4,
    RB_DOWN = 8,
    RB_A = 16,
    RB_B = 32,
    RB_SELECT = 64,
    RB_START = 128
};
typedef enum {
    RB_TITLE,
    RB_HOW1,
    RB_HOW2,
    RB_OPTIONS,
    RB_HANDOFF,
    RB_GATE,
    RB_AIM,
    RB_SHOT,
    RB_RESOLVE,
    RB_FEEDBACK,
    RB_RESULTS,
    RB_PAUSE,
    RB_CONFIRM,
    RB_DIAGNOSTIC,
    RB_FAULT
} RBMode;
enum { RB_CUE_NONE, RB_CUE_READY, RB_CUE_WARN, RB_CUE_WIN };
typedef struct {
    uint8_t mode, menu, held, return_to, gate_to, confirm, repeat;
    uint8_t quick, music, sfx, delay, events, cue;
    uint16_t clock;
} RBUI;
extern RBUI rb_ui;

void rb_boot(void) RB_BANKED;
void rb_input(uint8_t held) RB_BANKED;
#endif
