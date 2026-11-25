#pragma bank 255
#include <gbdk/platform.h>
#include "music_manager.h"
#include "rb_control.h"

/* GB Studio SFX player frames, 256 Hz. Write sweep, duty/length,
   envelope and frequency to pulse 1. Timer and channel ownership stay
   with the engine mixer, which ducks that track and respects priorities. */
#define NOTE(freq, env, duty, wait)                                                                \
    ((uint8_t)(((uint8_t)(wait) << 4) | 1u)), 0xf8, 0, (duty), (env), ((freq) & 255),              \
        (0xc0 | ((freq) >> 8))
#define END 1, 7
static const uint8_t launch[] = {NOTE(1120, 0xb2, 0x92, 7), NOTE(1480, 0x82, 0x9e, 7), END};
static const uint8_t wall[] = {NOTE(810, 0x71, 0xb8, 5), END};
static const uint8_t hit[] = {NOTE(530, 0xa1, 0xb5, 8), END};
static const uint8_t steal[] = {NOTE(1610, 0xd2, 0x99, 12), NOTE(1870, 0xc2, 0x92, 12),
                                NOTE(1768, 0xc2, 0x92, 12), END};
static const uint8_t pickup[] = {NOTE(1770, 0xa1, 0x72, 8), NOTE(1880, 0x91, 0x73, 9), END};
static const uint8_t bank[] = {NOTE(1607, 0xb2, 0x9c, 12), NOTE(1754, 0xb2, 0x9c, 12),
                               NOTE(1828, 0xc2, 0x90, 15), END};
static const uint8_t drain[] = {NOTE(1460, 0xb3, 0x94, 12), NOTE(1070, 0xa2, 0x94, 12),
                                NOTE(575, 0x82, 0x98, 15), END};
static const uint8_t brake[] = {NOTE(1250, 0x92, 0x38, 5), NOTE(880, 0x71, 0x30, 8), END};
static const uint8_t ready[] = {NOTE(1665, 0x72, 0xa8, 6), NOTE(1750, 0x82, 0xa8, 8), END};
static const uint8_t warning[] = {NOTE(1860, 0x91, 0xb5, 7), END};
static const uint8_t win[] = {NOTE(1607, 0xc2, 0x90, 15), NOTE(1720, 0xb2, 0x90, 15),
                              NOTE(1754, 0xc2, 0x90, 15), NOTE(1828, 0xc3, 0x80, 15), END};

void rb_audio_update(void) BANKED {
    static uint8_t muted;
    uint8_t ev = rb_ui.events;
    uint8_t priority = 4;
    const uint8_t *sound;
    if (muted == rb_ui.music) {
        muted = !rb_ui.music;
        music_pause(muted);
    }
    if (!rb_ui.sfx)
        return;
    if (rb_ui.cue == RB_CUE_WIN) {
        sound = win;
        priority = 10;
    } else if (ev & RB_EV_STEAL) {
        sound = steal;
        priority = 9;
    } else if (ev & RB_EV_DRAIN) {
        sound = drain;
        priority = 8;
    } else if (ev & RB_EV_BANK) {
        sound = bank;
        priority = 8;
    } else if (ev & RB_EV_PICKUP) {
        sound = pickup;
        priority = 6;
    } else if (ev & RB_EV_BRAKE)
        sound = brake;
    else if (ev & RB_EV_LAUNCH)
        sound = launch;
    else if (ev & RB_EV_HIT)
        sound = hit;
    else if (rb_ui.cue == RB_CUE_READY)
        sound = ready;
    else if (rb_ui.cue == RB_CUE_WARN)
        sound = warning;
    else if (ev & RB_EV_WALL) {
        sound = wall;
        priority = 2;
    } else
        return;
    music_play_sfx(CURRENT_BANK, sound, MUSIC_CH_1, priority);
}
