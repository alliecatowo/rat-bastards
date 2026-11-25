#ifndef RB_ART_H
#define RB_ART_H

#include <gb/gb.h>

/* Text tiles use 7-bit ASCII with a 96-tile offset, including space. */
#define RB_CH(c) ((uint8_t)((c) + 96))
#define RB_G_BAG 224u
#define RB_G_BANK 225u
#define RB_G_P1 226u
#define RB_G_P2 227u
#define RB_G_BRAKE 228u
#define RB_G_POWER 229u
#define RB_G_CURSOR 230u
#define RB_G_CLOCK 231u
#define RB_G_CHEESE 232u

/* Text on ink background. Player 1 uses a diamond, player 2 a double bar. */
#define RB_P_TEXT 7u
#define RB_P_P1 4u
#define RB_P_P2 5u
#define RB_P_GOLD 6u

/* Native sprite IDs, two 8x16 halves per rat. All frames face right. */
#define RB_S_RAT(player,pose) ((uint8_t)((player)*16u + (pose)*4u))
#define RB_POSE_IDLE 0u
#define RB_POSE_SLIDE 1u
#define RB_POSE_BRAKE 2u
#define RB_POSE_STUN 3u
#define RB_S_CHEESE 32u
#define RB_S_DOT 34u
#define RB_S_HIT 36u
#define RB_S_SKID 38u
#define RB_S_MARK 40u
#define RB_S_FALL 42u
#define RB_S_BANK 44u
#define RB_S_END 46u
#define RB_S_STEAL 48u
#define RB_S_PICKUP 50u
#define RB_OBJ_P1 0u
#define RB_OBJ_P2 1u
#define RB_OBJ_GOLD 2u
#define RB_OBJ_LIGHT 3u

/* bg() updates the scene background and CGB palette; it preserves font and
   OBJ allocations. All three calls restore VBK to zero before returning. */
void rb_art_bg(uint8_t title) BANKED;
void rb_art_font(void) BANKED;
void rb_art_sprites(void) BANKED;
void rb_art_restore(uint8_t y, uint8_t h) BANKED;
void rb_art_pad(uint8_t tile_x, uint8_t tile_y, uint8_t live) BANKED;

#endif
