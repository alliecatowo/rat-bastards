#pragma bank 255
#include <string.h>
#include <gb/cgb.h>
#include "actor.h"
#include "rb_art.h"
#include "rb_control.h"
#include "rb_render.h"
#include "rb_diagnostic.h"

#define W rb_world
#define UI rb_ui
static uint8_t last_mode, last_menu, last_options, last_skin;
static uint8_t last_angle, end_x, end_y, uncertain;
static uint8_t pad_x[4], pad_y[4], pad_live[4];
static uint8_t last_hud[12];
static uint8_t sprite_count, face_left[2];
static OAM_item_t sprites[10];
static uint8_t effect, life, from_x, from_y, effect_id, effect_owner, steal_notice;
uint16_t rb_native_check;

static uint8_t rx(uint8_t i) { return (uint16_t)W.rats[i].x / RB_SCALE; }
static uint8_t ry(uint8_t i) { return RB_HUD_HEIGHT + (uint16_t)W.rats[i].y / RB_SCALE; }

static void tile(uint8_t x, uint8_t y, uint8_t t, uint8_t pal) {
    set_bkg_attribute_xy(x, y, pal);
    set_bkg_tile_xy(x, y, t);
}
static void label(uint8_t x, uint8_t y, const char *s, uint8_t pal) {
    uint8_t buf[20], n = 0;
    while (*s && n < 20 - x)
        buf[n++] = RB_CH(*s++);
    if (!n)
        return;
    VBK_REG = 1;
    fill_bkg_rect(x, y, n, 1, pal);
    VBK_REG = 0;
    set_bkg_tiles(x, y, n, 1, buf);
}
static void number(uint8_t x, uint8_t y, uint16_t v, uint8_t pal) {
    char buf[6];
    uint8_t n = 5;
    buf[n] = 0;
    do {
        buf[--n] = '0' + (v % 10);
        v /= 10;
    } while (v && n);
    label(x, y, buf + n, pal);
}
static void panel(uint8_t x, uint8_t y, uint8_t w, uint8_t h) {
    VBK_REG = 1;
    fill_bkg_rect(x, y, w, h, RB_P_TEXT);
    VBK_REG = 0;
    fill_bkg_rect(x, y, w, h, RB_CH(' '));
}
static void choice(uint8_t x, uint8_t y, uint8_t index, const char *name) {
    uint8_t pal = index == UI.menu ? RB_P_GOLD : RB_P_TEXT;
    tile(x, y, index == UI.menu ? RB_G_CURSOR : RB_CH(' '), pal);
    label(x + 2, y, name, pal);
}
static void scene_menu(uint8_t entering) {
    uint8_t mode = UI.mode;
    if (mode == RB_TITLE) {
        choice(3, 12, 0, "PLAY");
        choice(3, 14, 1, "HOW TO PLAY");
        choice(3, 16, 2, "OPTIONS");
        return;
    }
    if (entering) {
        panel(1, 3, 18, 14);
        if (mode == RB_OPTIONS || mode == RB_HOW1 || mode == RB_HOW2 || mode == RB_DIAGNOSTIC) {
            panel(0, 0, 20, 3);
            label(2, 1, "RAT BASTARDS", RB_P_P1);
        }
    }
    if (mode == RB_HOW1 || mode == RB_HOW2) {
        label(2, 4, mode == RB_HOW1 ? "THE SHOT    1/2" : "THE HAUL    2/2", RB_P_GOLD);
        if (mode == RB_HOW1) {
            label(2, 6, "LEFT/RIGHT  AIM", RB_P_TEXT);
            label(2, 8, "UP/DOWN    POWER", RB_P_TEXT);
            label(2, 10, "A  LAUNCH", RB_P_TEXT);
            label(2, 12, "B  BRAKE ONCE", RB_P_TEXT);
        } else {
            tile(2, 6, RB_G_BAG, RB_P_GOLD);
            label(4, 6, "CARRY UP TO 3", RB_P_TEXT);
            label(2, 8, "HIT RAT: STEAL 1", RB_P_TEXT);
            tile(2, 10, RB_G_BANK, RB_P_GOLD);
            label(4, 10, "STOP HOME: BANK", RB_P_TEXT);
            label(2, 12, "BANK 6. FINISH", RB_P_TEXT);
            label(2, 13, "THE ROUND.", RB_P_TEXT);
        }
        label(2, 15, mode == RB_HOW1 ? "B BACK    A NEXT" : "B BACK    A DONE", RB_P_GOLD);
    } else if (mode == RB_OPTIONS) {
        label(3, 4, "OPTIONS", RB_P_GOLD);
        choice(2, 7, 0, UI.quick ? "CLOCK  QUICK 8S" : "CLOCK  UNTIMED ");
        choice(2, 10, 1, UI.music ? "MUSIC   ON " : "MUSIC   OFF");
        choice(2, 13, 2, UI.sfx ? "SOUND   ON " : "SOUND   OFF");
        label(2, 15, "B BACK", RB_P_GOLD);
    } else if (mode == RB_PAUSE) {
        label(3, 4, "PAUSED", RB_P_GOLD);
        choice(3, 7, 0, "RESUME");
        choice(3, 10, 1, "RESTART MATCH");
        choice(3, 13, 2, "TITLE");
    } else if (mode == RB_CONFIRM) {
        label(2, 5, UI.confirm == 1 ? "RESTART MATCH?" : "QUIT TO TITLE?", RB_P_GOLD);
        label(2, 7, "SCORES WILL RESET", RB_P_TEXT);
        choice(3, 10, 0, "GO BACK");
        choice(3, 13, 1, UI.confirm == 1 ? "RESTART" : "QUIT");
    } else if (mode == RB_RESULTS) {
        uint8_t p = W.winner ? RB_P_P2 : RB_P_P1;
        label(3, 4, "FINAL TAKE", RB_P_GOLD);
        tile(2, 6, W.winner ? RB_G_P2 : RB_G_P1, p);
        label(4, 6, W.winner ? "PLAYER 2 WINS!" : "PLAYER 1 WINS!", p);
        label(3, 9, "P1", RB_P_P1);
        tile(6, 9, RB_G_BANK, RB_P_P1);
        number(7, 9, W.rats[0].bank, RB_P_P1);
        label(11, 9, "P2", RB_P_P2);
        tile(14, 9, RB_G_BANK, RB_P_P2);
        number(15, 9, W.rats[1].bank, RB_P_P2);
        choice(3, 12, 0, "REMATCH");
        choice(3, 14, 1, "TITLE");
    } else if (mode == RB_DIAGNOSTIC) {
        static const char hex[] = "0123456789ABCDEF";
        uint8_t i;
        label(3, 5, "SIM CHECK", RB_P_GOLD);
        if (entering)
            rb_native_check = rb_diagnostic();
        for (i = 0; i < 4; i++)
            tile(7 + i, 9, RB_CH(hex[(rb_native_check >> (12 - i * 4)) & 15]), RB_P_TEXT);
        label(3, 14, "B BACK", RB_P_GOLD);
    } else {
        label(2, 6, "BOARD FAULT", RB_P_GOLD);
        label(2, 14, "B TITLE", RB_P_TEXT);
    }
}
static void pads(uint8_t forced) {
    uint8_t i;
    /* A refill can re-use a vacated slot at a different coordinate. Remove
       old tiles first, so changing slot ownership cannot erase a new one. */
    for (i = 0; i < RB_SLOTS; i++) {
        const RBPickup *p = &W.pickups[i];
        if (pad_live[i] && (!p->live || pad_x[i] != p->x || pad_y[i] != p->y))
            rb_art_pad(pad_x[i] / 8, 2 + pad_y[i] / 8, 0);
    }
    for (i = 0; i < RB_SLOTS; i++) {
        const RBPickup *p = &W.pickups[i];
        if (p->live && (forced || !pad_live[i] || pad_x[i] != p->x || pad_y[i] != p->y))
            rb_art_pad(p->x / 8, 2 + p->y / 8, 1);
        pad_live[i] = p->live;
        pad_x[i] = p->x;
        pad_y[i] = p->y;
    }
}
static void HUD(uint8_t force) {
    uint8_t i, p, x;
    for (i = 0; i < 2; i++) {
        p = i ? RB_P_P2 : RB_P_P1;
        x = i * 10;
        if (force) {
            tile(x, 0, i ? RB_G_P2 : RB_G_P1, p);
            label(x + 1, 0, i ? "P2" : "P1", p);
            tile(x + 4, 0, RB_G_BAG, p);
            set_bkg_attribute_xy(x + 5, 0, p);
            tile(x + 7, 0, RB_G_BANK, p);
        }
        if (force || last_hud[i] != W.rats[i].bag)
            set_bkg_tile_xy(x + 5, 0, RB_CH('0' + W.rats[i].bag));
        if (force || last_hud[i + 2] != (uint8_t)W.rats[i].bank)
            number(x + 8, 0, W.rats[i].bank, p);
        last_hud[i] = W.rats[i].bag;
        last_hud[i + 2] = (uint8_t)W.rats[i].bank;
    }
    i = W.active;
    p = i ? RB_P_P2 : RB_P_P1;
    if (force || last_hud[4] != i || last_hud[5] != W.rats[i].power) {
        tile(0, 1, i ? RB_G_P2 : RB_G_P1, p);
        tile(2, 1, RB_G_POWER, RB_P_GOLD);
        label(3, 1, W.rats[i].power == 2 ? "HI " : W.rats[i].power == 1 ? "MID" : "LOW", p);
        last_hud[4] = i;
        last_hud[5] = W.rats[i].power;
    }
    i = (UI.mode == RB_SHOT || UI.mode == RB_RESOLVE) && (W.brake_used || W.rats[W.active].fallen);
    if (force || last_hud[6] != i) {
        label(7, 1, i ? "B USED " : "B BRAKE", i ? RB_P_TEXT : p);
        last_hud[6] = i;
    }
    if (UI.quick && (UI.mode == RB_AIM || UI.mode == RB_GATE)) {
        i = (UI.clock + 59) / 60;
        if (force || last_hud[7] != i) {
            tile(17, 1, RB_G_CLOCK, RB_P_GOLD);
            number(18, 1, i, RB_P_GOLD);
            last_hud[7] = i;
        }
    } else if (force) {
        label(16, 1, "R", RB_P_TEXT);
        number(17, 1, W.round, RB_P_TEXT);
    }
}
static void sprite(uint8_t x, uint8_t y, uint8_t id, uint8_t attr) {
    OAM_item_t *s = &sprites[sprite_count++];
    s->x = x;
    s->y = y;
    s->tile = id;
    s->prop = attr | S_BANK;
}
void rb_emit_oam(void) BANKED {
    /* Called after actors_render(), before the engine commits its shadow
       buffer. This scene owns zero conventional actors and at most ten OBJs. */
    OAM_item_t *base = (OAM_item_t *)((uint16_t)__render_shadow_OAM << 8);
    memcpy(base + allocated_hardware_sprites, sprites, sprite_count * sizeof(OAM_item_t));
    allocated_hardware_sprites += sprite_count;
}
static uint8_t mask_id(uint8_t mask) { return (mask & 1) ? 0 : 1; }
static void take_event(void) {
    uint8_t ev = UI.events;
    if (ev & RB_EV_STEAL) {
        effect = RB_S_STEAL;
        effect_id = W.victim;
        effect_owner = W.active;
    } else if (ev & RB_EV_DRAIN) {
        effect = RB_S_FALL;
        effect_id = mask_id(W.drain_mask);
    } else if (ev & RB_EV_BANK) {
        effect = RB_S_BANK;
        effect_id = mask_id(W.bank_mask);
    } else if (life && (effect == RB_S_STEAL || effect == RB_S_FALL))
        return;
    else if (ev & RB_EV_PICKUP) {
        effect = RB_S_PICKUP;
        effect_id = mask_id(W.pickup_mask);
    } else if (ev & RB_EV_BRAKE) {
        effect = RB_S_SKID;
        effect_id = W.active;
    } else if (ev & (RB_EV_HIT | RB_EV_LAUNCH)) {
        effect = RB_S_HIT;
        effect_id = W.active;
    } else
        return;
    life = 16;
    from_x = rx(effect_id);
    from_y = ry(effect_id);
}
static void pieces(uint8_t mode) {
    uint8_t i, p, x, y, t, flip, pose;
    for (i = 0; i < 2; i++) {
        const RBRat *r = &W.rats[i];
        if (r->fallen)
            continue;
        if (r->vx > 6)
            face_left[i] = 0;
        if (r->vx < -6)
            face_left[i] = 1;
        if (mode == RB_AIM && i == W.active)
            face_left[i] = r->angle > 16 && r->angle < 48;
        flip = face_left[i] ? S_FLIPX : 0;
        pose = (r->vx || r->vy) ? RB_POSE_SLIDE : RB_POSE_IDLE;
        if (mode == RB_SHOT && i == W.active && W.brake_left)
            pose = RB_POSE_BRAKE;
        if (effect == RB_S_STEAL && life && i == effect_id)
            pose = RB_POSE_STUN;
        t = RB_S_RAT(i, pose);
        p = i | flip;
        x = rx(i);
        y = ry(i);
        sprite(x, y + 8, t + (flip ? 2 : 0), p);
        sprite(x + 8, y + 8, t + (flip ? 0 : 2), p);
    }
    i = W.active;
    x = rx(i);
    y = ry(i);
    if ((mode == RB_AIM || mode == RB_HANDOFF || mode == RB_SHOT) && !W.rats[i].fallen)
        sprite(x + 4, y + 1, RB_S_MARK, i);
    if (mode == RB_AIM) {
        uint8_t ex, ey;
        if (last_angle != W.rats[i].angle) {
            uncertain = rb_guide(&end_x, &end_y);
            last_angle = W.rats[i].angle;
        }
        ex = end_x;
        ey = end_y + RB_HUD_HEIGHT;
        uint8_t mx = (x + (uint16_t)ex) / 2, my = (y + (uint16_t)ey) / 2;
        sprite(4 + (x + (uint16_t)mx) / 2, 12 + (y + (uint16_t)my) / 2, RB_S_DOT, RB_OBJ_LIGHT);
        sprite(4 + mx, 12 + my, RB_S_DOT, RB_OBJ_LIGHT);
        sprite(4 + (ex + (uint16_t)mx) / 2, 12 + (ey + (uint16_t)my) / 2, RB_S_DOT, RB_OBJ_LIGHT);
        sprite(4 + ex, 12 + ey, uncertain ? RB_S_HIT : RB_S_END, RB_OBJ_GOLD);
    }
    if (life && mode != RB_AIM && mode != RB_GATE) {
        x = from_x;
        y = from_y;
        if (effect == RB_S_STEAL) {
            uint8_t progress = 16 - life;
            x += (int16_t)((int16_t)rx(effect_owner) - x) * progress / 16;
            y += (int16_t)((int16_t)ry(effect_owner) - y) * progress / 16 - 4;
        } else if (effect == RB_S_BANK) {
            uint8_t progress = 16 - life;
            x += (int16_t)((effect_id ? 140 : 60) - (int16_t)x) * progress / 16;
            y += (int16_t)(4 - (int16_t)y) * progress / 16;
        } else if (effect == RB_S_PICKUP)
            y -= 4 + (16 - life) / 2;
        sprite(x + 4, y + 12, effect, RB_OBJ_GOLD);
        --life;
    }
}
static uint8_t is_board(uint8_t m) {
    return m >= RB_HANDOFF && m <= RB_CONFIRM && m != RB_DIAGNOSTIC;
}
static uint8_t overlay(uint8_t m) { return m == RB_PAUSE || m == RB_CONFIRM || m == RB_RESULTS; }
void rb_draw_init(void) BANKED {
    last_mode = last_skin = last_menu = last_options = last_angle = 255;
    sprite_count = life = steal_notice = 0;
    face_left[0] = 0;
    face_left[1] = 1;
    memset(pad_live, 0, sizeof(pad_live));
}
void rb_draw(void) BANKED {
    uint8_t mode = UI.mode, board = is_board(mode), change = last_mode != mode;
    uint8_t opts = UI.quick | (UI.music << 1) | (UI.sfx << 2);
    uint8_t skin = mode == RB_TITLE ? 0 : board ? 1 : 2;
    uint8_t new_bg = skin != last_skin;
    uint8_t restore =
        change && (overlay(last_mode) || last_mode == RB_HANDOFF || last_mode == RB_FEEDBACK);
    uint8_t refresh = change || opts != last_options || UI.menu != last_menu;
    sprite_count = 0;
    if (new_bg) {
        rb_art_bg(skin == 0);
        rb_art_font();
        rb_art_sprites();
        memset(pad_live, 0, sizeof(pad_live));
        if (board)
            panel(0, 0, 20, 2);
    }
    if (!board || overlay(mode)) {
        if (refresh)
            scene_menu(change);
    } else {
        if (restore && !new_bg) {
            if (overlay(last_mode))
                rb_art_restore(3, 14);
            else
                rb_art_restore(14, 3);
        }
        if (change || UI.events & (RB_EV_PICKUP | RB_EV_DRAIN))
            pads(restore || new_bg);
        if (change && mode == RB_AIM)
            last_angle = 255;
        if (change)
            panel(0, 1, 20, 1);
        HUD(change || new_bg);
        if (change && mode == RB_HANDOFF) {
            panel(1, 14, 18, 3);
            if (W.tie)
                label(2, 14, "TIED! EXTRA ROUND", RB_P_GOLD);
            else if (W.target_reached)
                label(2, 14, "FINISH THE ROUND", RB_P_GOLD);
            else
                label(2, 14, "PASS TO", RB_P_TEXT);
            tile(2, 16, W.active ? RB_G_P2 : RB_G_P1, W.active ? RB_P_P2 : RB_P_P1);
            label(4, 16, W.active ? "P2   A READY" : "P1   A READY", W.active ? RB_P_P2 : RB_P_P1);
        }
        if (mode == RB_FEEDBACK && change) {
            panel(1, 15, 18, 2);
            if (W.watchdog)
                label(2, 15, "WATCHDOG RECOVERY", RB_P_GOLD);
            else if (W.tie)
                label(2, 15, "TIED! EXTRA ROUND", RB_P_GOLD);
            else if (W.target_reached)
                label(2, 15, "TARGET REACHED!", RB_P_GOLD);
            else if (W.bank_mask)
                label(2, 15,
                      W.bank_mask == 3   ? "BOTH RATS BANK!"
                      : W.bank_mask == 1 ? "P1 BANKED!"
                                         : "P2 BANKED!",
                      RB_P_GOLD);
            else
                label(2, 15, "SHOT COMPLETE", RB_P_TEXT);
        }
        if (change && mode == RB_HANDOFF)
            life = 0;
        take_event();
        /* Defer the optional banner to a quiet tick. The bag counter and
           travelling cheese are visible on the collision frame itself. */
        if (change)
            steal_notice = 0;
        if (UI.events & RB_EV_STEAL)
            steal_notice = 1;
        else if (mode == RB_SHOT && !UI.events && steal_notice == 1) {
            label(7, 1, W.active ? "P2 STOLE 1   " : "P1 STOLE 1   ", RB_P_GOLD);
            steal_notice = 2;
        } else if (mode == RB_SHOT && !UI.events && steal_notice == 2 && life <= 1) {
            label(7, 1, W.brake_used ? "B USED   R   " : "B BRAKE  R   ",
                  W.active ? RB_P_P2 : RB_P_P1);
            number(17, 1, W.round, RB_P_TEXT);
            steal_notice = 0;
        }
        pieces(mode);
    }
    last_skin = skin;
    last_options = opts;
    last_menu = UI.menu;
    last_mode = mode;
}
