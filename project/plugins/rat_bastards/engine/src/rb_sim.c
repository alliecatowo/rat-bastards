#ifdef __SDCC
#pragma bank 255
#endif
#include "rb_sim.h"
#include <string.h>

RBWorld rb_world;
RBWorld rb_watchdog_state;
#define W rb_world
#define FP(n) ((int16_t)((n) * RB_SCALE))
#define R FP(RB_RADIUS)
#define DIA FP(2 * RB_RADIUS)

typedef struct { uint8_t x, y; } Point;
static const Point pads[RB_PADS] = {
    {60,36}, {100,92}, {100,36}, {60,92}, {52,60}, {108,60}, {68,28}, {92,28}
};
static const Point homes[2][4] = {
    {{24,64}, {24,48}, {24,80}, {40,64}},
    {{136,64}, {136,48}, {136,80}, {120,64}}
};
/* Screen-positive Y, clockwise, signed 1/64 pixel direction samples. */
static const int8_t cosine[64] = {
    64,64,63,61,59,56,53,49,45,41,36,30,24,19,12,6,
    0,-6,-12,-19,-24,-30,-36,-41,-45,-49,-53,-56,-59,-61,-63,-64,
    -64,-64,-63,-61,-59,-56,-53,-49,-45,-41,-36,-30,-24,-19,-12,-6,
    0,6,12,19,24,30,36,41,45,49,53,56,59,61,63,64
};
static const uint8_t speeds[3] = { RB_SPEED_LOW, RB_SPEED_MEDIUM, RB_SPEED_HIGH };
/* Fixed mask per unordered pair, independent of participating count. */
static const uint8_t bits[RB_MAX_RATS] = {1,2,4,8};
static const uint8_t pair_bits[3][4] = {{0,1,2,4},{0,0,8,16},{0,0,0,32}};

static int16_t magnitude(int16_t a) { return a < 0 ? -a : a; }
#include "rb_quarters.h"
/* Table extension from (512+k)^2/4 = k^2/4 + 256*k + 65536.
   Bounded contact products only: |a|+|b| < 2048. */
static int32_t quarter(uint16_t n) {
    uint16_t k = n & 511u;
    int32_t q = rb_quarters[k];
    if (n & 512u) q += 65536L + ((int32_t)k * 256);
    if (n & 1024u) q += 262144L + ((int32_t)(n & 1023u) * 512);
    return q;
}
static int32_t sq(int16_t a) {
    uint16_t u = (uint16_t)magnitude(a);
    return quarter(u)*4 + (u&1u);
}
static int32_t product(int16_t a, int16_t b) {
    /* a+b and a-b have identical parity, so the two truncations cancel. */
    return quarter((uint16_t)magnitude(a+b))-quarter((uint16_t)magnitude(a-b));
}
static uint8_t next_id(uint8_t id) { return ++id == W.count ? 0 : id; }

static void clear_events(void) {
    W.events = W.bank_mask = W.drain_mask = W.pickup_mask = 0;
    W.created = W.discarded = 0;
    W.victim = RB_NONE;
}

/* No squares until both axes pass the bounded broad phase. */
static uint8_t within(int16_t dx, int16_t dy, int16_t radius) {
    if (dx < -radius || dx > radius || dy < -radius || dy > radius) return 0;
    return sq(dx) + sq(dy) <= sq(radius);
}
static int16_t rect_axis(int16_t value, int16_t lo, int16_t hi) {
    if (value < lo) return value - lo;
    if (value > hi) return value - hi;
    return 0;
}
static uint8_t static_clear(int16_t x, int16_t y, int16_t radius) {
    int16_t dx, dy;
    if (x < FP(RB_WALL_L) + radius || x > FP(RB_WALL_R) - radius ||
        y < FP(RB_WALL_T) + radius || y > FP(RB_WALL_B) - radius) return 0;
    dx = rect_axis(x, FP(RB_BLOCK_L), FP(RB_BLOCK_R));
    dy = rect_axis(y, FP(RB_BLOCK_T), FP(RB_BLOCK_B));
    if (magnitude(dx) >= radius || magnitude(dy) >= radius) return 1;
    return sq(dx) + sq(dy) >= sq(radius);
}
static uint8_t placement_clear(uint8_t px, uint8_t py, uint8_t rat) {
    uint8_t i;
    int16_t x = FP(px), y = FP(py);
    int16_t radius = rat ? R : FP(RB_PICKUP_RADIUS);
    int16_t rat_distance = rat ? DIA : FP(RB_PICKUP_DISTANCE);
    int16_t cheese_distance = rat ? FP(RB_PICKUP_DISTANCE) : FP(2 * RB_PICKUP_RADIUS);
    if (!static_clear(x, y, radius)) return 0;
    if (within(x-FP(RB_DRAIN_X), y-FP(RB_DRAIN_Y), FP(RB_DRAIN_R)+radius)) return 0;
    for (i=0; i<W.count; ++i) {
        const RBRat *r = &W.rats[i];
        if (!r->fallen && within(x-r->x, y-r->y, rat_distance)) return 0;
    }
    for (i=0; i<RB_SLOTS; ++i) {
        const RBPickup *p = &W.pickups[i];
        if (p->live && within(x-FP(p->x), y-FP(p->y), cheese_distance)) return 0;
    }
    return 1;
}
uint8_t rb_spawn_clear(uint8_t x, uint8_t y) RB_BANKED {
    return placement_clear(x, y, 1);
}

static void refill(void) {
    uint8_t slot = 0, attempt;
    for (attempt=0; attempt<RB_PADS; ++attempt) {
        const Point *p;
        while (slot < RB_SLOTS && W.pickups[slot].live) ++slot;
        if (slot == RB_SLOTS) return;
        p = &pads[W.cursor];
        W.cursor = (W.cursor+1u) & (RB_PADS-1u);
        if (placement_clear(p->x, p->y, 0)) {
            W.pickups[slot].x = p->x;
            W.pickups[slot].y = p->y;
            W.pickups[slot].live = 1;
            ++W.created;
        }
    }
}
void rb_refill(void) RB_BANKED {
    W.created = 0;
    refill();
}
void rb_init(uint8_t starter) RB_BANKED {
    uint8_t i;
    memset(&W, 0, sizeof(W));
    W.count = 2;
    W.round = 1;
    W.winner = W.victim = RB_NONE;
    W.starter = W.active = starter & 1u;
    for (i=0; i<W.count; ++i) {
        W.rats[i].x = FP(homes[i][0].x);
        W.rats[i].y = FP(homes[i][0].y);
        W.rats[i].power = 1;
        W.rats[i].angle = i ? RB_OPENING_ANGLE+32 : RB_OPENING_ANGLE;
    }
    refill();
}
void rb_launch(void) RB_BANKED {
    RBRat *r = &W.rats[W.active];
    uint8_t speed = speeds[r->power], angle = r->angle;
    clear_events();
    W.tick = W.stolen_mask = W.contact_mask = W.rest = 0;
    W.brake_used = W.brake_left = W.settled = W.resolved = 0;
    W.target_reached = W.tie = 0;
    /* Signed product <= 64*176 = 11264 on SM83 and host. */
    r->vx = (int16_t)(cosine[angle] * (int16_t)speed) / RB_SCALE;
    r->vy = (int16_t)(cosine[(angle-16u)&63u] * (int16_t)speed) / RB_SCALE;
    W.events = RB_EV_LAUNCH;
}

/* For contact distances <= 640, start with the ROM bucket's lower bound.
   (r+1)^2 = r^2 + 2*r + 1. Near wall/rat contact the loop runs 0–2 times. */
static uint16_t isqrt32(uint32_t a) {
    uint16_t r = rb_root_floor[a >> 10];
    uint16_t odd = r+r+1u;
    uint32_t next = (uint32_t)sq((int16_t)r)+odd;
    while (next <= a) {
        ++r;
        odd += 2;
        next += odd;
    }
    return r;
}
/* Native 32-bit division tries 32 quotient bits. These four collision
   divisions return signed components bounded by 642 fixed units, so only
   ten trials can affect the result. Non-negative division rounds down and
   reapplying sign gives C99 truncation to zero. */
static int16_t component_div(int32_t n, int32_t d) {
    uint16_t result=0, bit;
    uint32_t rem=(uint32_t)(n<0 ? -n : n), divisor=(uint32_t)d;
    if (rem < (divisor << 4)) { divisor <<= 3; bit=8; }
    else if (rem < (divisor << 8)) { divisor <<= 7; bit=128; }
    else { divisor <<= 9; bit=512; }
    while (bit) {
        if (rem >= divisor) { rem -= divisor; result |= bit; }
        bit >>= 1;
        divisor >>= 1;
    }
    return n<0 ? -(int16_t)result : (int16_t)result;
}
/* A projected dot can exceed 16 bits. Splitting at a byte gives two
   bounded products handled by the same exact quarter-square table. */
static int32_t projected_product(int32_t dot, int16_t component) {
    uint32_t u=(uint32_t)(dot<0 ? -dot : dot);
    int32_t value=product((int16_t)(u >> 8), component)*256L + product((uint8_t)u, component);
    return dot<0 ? -value : value;
}
static int16_t rebound(int16_t v) {
    /* Native speed < 256; the 16-bit product fits. C99 division is to zero. */
    return -(v * RB_WALL_REST_NUM / RB_WALL_REST_DEN);
}
static void wall_x(RBRat *r, int16_t legal, uint8_t left_face) {
    r->x = legal;
    if (left_face ? r->vx < 0 : r->vx > 0) {
        r->vx = rebound(r->vx);
        W.events |= RB_EV_WALL;
    }
}
static void wall_y(RBRat *r, int16_t legal, uint8_t top_face) {
    r->y = legal;
    if (top_face ? r->vy < 0 : r->vy > 0) {
        r->vy = rebound(r->vy);
        W.events |= RB_EV_WALL;
    }
}
/* Integer normal projection can inject one unit of tangential speed on a
   grazing hit. Choose the adjacent momentum exchange only if it dissipates
   energy. "incoming" is v1-v2 for a pair and 2*v for static geometry.
   Delta energy is proportional to J dot (J-incoming). */
static void limit_impulse(int16_t *jx, int16_t *jy, int16_t ix, int16_t iy) {
    int16_t x=*jx, y=*jy;
    int32_t gain=product(x, x-ix) + product(y, y-iy);
    if (gain > 0) {
        int16_t gx=ix-2*x, gy=iy-2*y;
        if (magnitude(gx) >= magnitude(gy)) {
            if (magnitude(gx)-1 >= gain) { *jx += gx>0 ? 1 : -1; return; }
        } else if (magnitude(gy)-1 >= gain) { *jy += gy>0 ? 1 : -1; return; }
        /* Sub-unit grazing projection without a safe adjacent exchange. */
        *jx = *jy = 0;
    }
}
static void collide_static(RBRat *r) {
    int16_t dx, dy, dist;
    int32_t d2, dot;
    if (r->x < FP(RB_WALL_L)+R) wall_x(r, FP(RB_WALL_L)+R, 1);
    if (r->x > FP(RB_WALL_R)-R) wall_x(r, FP(RB_WALL_R)-R, 0);
    if (r->y < FP(RB_WALL_T)+R) wall_y(r, FP(RB_WALL_T)+R, 1);
    if (r->y > FP(RB_WALL_B)-R) wall_y(r, FP(RB_WALL_B)-R, 0);
    if (r->x <= FP(RB_BLOCK_L)-R || r->x >= FP(RB_BLOCK_R)+R ||
        r->y <= FP(RB_BLOCK_T)-R || r->y >= FP(RB_BLOCK_B)+R) return;
    dx = rect_axis(r->x, FP(RB_BLOCK_L), FP(RB_BLOCK_R));
    dy = rect_axis(r->y, FP(RB_BLOCK_T), FP(RB_BLOCK_B));
    if (!dx && !dy) {
        /* Deep overlap fallback, e.g. a compressed three-body cluster. */
        int16_t left = r->x-FP(RB_BLOCK_L), right = FP(RB_BLOCK_R)-r->x;
        int16_t top = r->y-FP(RB_BLOCK_T), bottom = FP(RB_BLOCK_B)-r->y;
        if (left <= right && left <= top && left <= bottom) dx = -1;
        else if (right <= top && right <= bottom) dx = 1;
        else dy = top <= bottom ? -1 : 1;
    }
    if (!dy) {
        if (dx < 0) wall_x(r, FP(RB_BLOCK_L)-R, 0);
        else wall_x(r, FP(RB_BLOCK_R)+R, 1);
        return;
    }
    if (!dx) {
        if (dy < 0) wall_y(r, FP(RB_BLOCK_T)-R, 0);
        else wall_y(r, FP(RB_BLOCK_B)+R, 1);
        return;
    }
    d2 = sq(dx) + sq(dy);
    if (d2 >= (int32_t)R*R) return;
    dist = (int16_t)isqrt32((uint32_t)d2);
    dot = product(r->vx, dx) + product(r->vy, dy);
    if (dot < 0) {
        /* 1+e = 15/8; <= 256*2*320*15/8*320 fits signed 32 bits. */
        dot = dot * (RB_WALL_REST_DEN+RB_WALL_REST_NUM) / RB_WALL_REST_DEN;
        int16_t jx=component_div(projected_product(dot,dx), d2), jy=component_div(projected_product(dot,dy), d2);
        limit_impulse(&jx,&jy,2*r->vx,2*r->vy);
        r->vx -= jx;
        r->vy -= jy;
        W.events |= RB_EV_WALL;
    }
    r->x += component_div(product(dx, R-dist+2), dist);
    r->y += component_div(product(dy, R-dist+2), dist);
}

/* Return an active-victim bit for a new genuine closing contact. */
static uint8_t collide_pair(uint8_t a, uint8_t b) {
    RBRat *one = &W.rats[a], *two = &W.rats[b];
    int16_t dx = two->x-one->x, dy = two->y-one->y;
    int16_t dist, vx, vy, correction, nx, ny;
    uint8_t pair = pair_bits[a][b], victims = 0;
    int32_t d2, dot;
    if (dx < -DIA || dx > DIA || dy < -DIA || dy > DIA) {
        W.contact_mask &= (uint8_t)~pair;
        return 0;
    }
    d2 = sq(dx) + sq(dy);
    if (d2 > (int32_t)DIA*DIA) {
        W.contact_mask &= (uint8_t)~pair;
        return 0;
    }
    vx = one->vx-two->vx;
    vy = one->vy-two->vy;
    if (!d2) {
        /* Orient normal with incoming relative motion; fixed +X at rest. */
        dx = vx; dy = vy;
        if (!dx && !dy) dx = 1;
        d2 = sq(dx)+sq(dy);
        dist = (int16_t)isqrt32((uint32_t)d2);
        correction = DIA+2;
    } else {
        dist = (int16_t)isqrt32((uint32_t)d2);
        correction = dist < DIA ? DIA-dist+2 : 0;
    }
    dot = product(vx, dx) + product(vy, dy);
    if (dot > 0) {
        /* (1+e)/2 for equal masses. Relative speed <= 2*256,
           |normal component| <= 640; scaled projection fits int32_t. */
        dot = dot * (RB_WALL_REST_DEN+RB_WALL_REST_NUM) / (2*RB_WALL_REST_DEN);
        nx = component_div(projected_product(dot,dx), d2);
        ny = component_div(projected_product(dot,dy), d2);
        limit_impulse(&nx,&ny,vx,vy);
        one->vx -= nx; one->vy -= ny;
        two->vx += nx; two->vy += ny;
        if (!(W.contact_mask & pair)) {
            W.events |= RB_EV_HIT;
            if (a == W.active) victims = bits[b];
            if (b == W.active) victims = bits[a];
        }
    }
    W.contact_mask |= pair;
    if (correction) {
        /* Split the full correction. The second body gets the integer
           remainder to avoid a permanent one-unit quantization overlap. */
        int16_t ax, ay;
        nx = component_div(product(dx, correction), dist);
        ny = component_div(product(dy, correction), dist);
        ax = nx/2; ay = ny/2;
        one->x -= ax; one->y -= ay;
        two->x += nx-ax; two->y += ny-ay;
    }
    return victims;
}

static void steal(uint8_t victims) {
    uint8_t i, steps;
    RBRat *thief = &W.rats[W.active];
    victims &= (uint8_t)~W.stolen_mask;
    if (!victims || thief->bag >= RB_CARRY) return;
    i = W.active;
    for (steps=1; steps<W.count; ++steps) {
        i = next_id(i);
        if ((victims & bits[i]) && W.rats[i].bag) {
            --W.rats[i].bag;
            ++thief->bag;
            W.stolen_mask |= bits[i];
            W.victim = i;
            W.events |= RB_EV_STEAL;
            if (thief->bag == RB_CARRY) break;
        }
    }
}
static void drains(void) {
    uint8_t i;
    for (i=0; i<W.count; ++i) {
        RBRat *r = &W.rats[i];
        if (r->fallen || !within(r->x-FP(RB_DRAIN_X), r->y-FP(RB_DRAIN_Y), FP(RB_DRAIN_R))) continue;
        W.discarded += r->bag;
        r->bag = 0;
        r->fallen = 1;
        r->vx = r->vy = 0;
        if (i == W.active) W.brake_left = 0;
        W.drain_mask |= bits[i];
        W.events |= RB_EV_DRAIN;
    }
}
/* One coarse unit is four pixels (the high byte of a fixed position). An
   eight-pixel circle can span at most two coarse units on either axis.
   This keeps most of the four slots out of any full precision arithmetic. */
static uint8_t near_cell(uint8_t px, uint8_t py, uint8_t x, uint8_t y) {
    return (uint8_t)(px-x+2u)<=4u && (uint8_t)(py-y+2u)<=4u;
}
static void collect_two(void) {
    uint8_t i, eligible=0;
    uint8_t x0=(uint8_t)((uint16_t)W.rats[0].x >> 8);
    uint8_t y0=(uint8_t)((uint16_t)W.rats[0].y >> 8);
    uint8_t x1=(uint8_t)((uint16_t)W.rats[1].x >> 8);
    uint8_t y1=(uint8_t)((uint16_t)W.rats[1].y >> 8);
    if (!W.rats[0].fallen && W.rats[0].bag<RB_CARRY) eligible |= 1;
    if (!W.rats[1].fallen && W.rats[1].bag<RB_CARRY) eligible |= 2;
    for (i=0; i<RB_SLOTS && eligible; ++i) {
        RBPickup *p=&W.pickups[i];
        uint8_t near=0, px, py, winner;
        int32_t d0=INT32_MAX, d1=INT32_MAX;
        if (!p->live) continue;
        px=p->x >> 2; py=p->y >> 2;
        if ((eligible & 1u) && near_cell(px,py,x0,y0)) near|=1;
        if ((eligible & 2u) && near_cell(px,py,x1,y1)) near|=2;
        if (!near) continue;
        if (near & 1u) d0=sq(W.rats[0].x-FP(p->x))+sq(W.rats[0].y-FP(p->y));
        if (near & 2u) d1=sq(W.rats[1].x-FP(p->x))+sq(W.rats[1].y-FP(p->y));
        winner=d0==d1 ? W.active : d1<d0;
        if ((winner ? d1 : d0) <= (int32_t)FP(RB_PICKUP_DISTANCE)*FP(RB_PICKUP_DISTANCE)) {
            p->live=0;
            if (++W.rats[winner].bag == RB_CARRY) eligible &= (uint8_t)~bits[winner];
            W.pickup_mask |= bits[winner];
            W.events |= RB_EV_PICKUP;
        }
    }
}
static void collect(void) {
    uint8_t s;
    for (s=0; s<RB_SLOTS; ++s) {
        RBPickup *p = &W.pickups[s];
        int16_t x, y;
        uint8_t i, step, best = RB_NONE;
        int32_t best_d2 = (int32_t)FP(RB_PICKUP_DISTANCE)*FP(RB_PICKUP_DISTANCE)+1;
        if (!p->live) continue;
        x = FP(p->x); y = FP(p->y);
        i = W.active;
        for (step=0; step<W.count; ++step) {
            const RBRat *r = &W.rats[i];
            if (!r->fallen && r->bag < RB_CARRY) {
                int16_t dx = r->x-x;
                if (dx >= -FP(RB_PICKUP_DISTANCE) && dx <= FP(RB_PICKUP_DISTANCE)) {
                    int16_t dy = r->y-y;
                    if (dy >= -FP(RB_PICKUP_DISTANCE) && dy <= FP(RB_PICKUP_DISTANCE)) {
                        int32_t d2 = sq(dx)+sq(dy);
                        if (d2 < best_d2) { best_d2 = d2; best = i; }
                    }
                }
            }
            i = next_id(i);
        }
        if (best != RB_NONE) {
            ++W.rats[best].bag;
            p->live = 0;
            W.pickup_mask |= bits[best];
            W.events |= RB_EV_PICKUP;
        }
    }
}
static void integrate_rat(RBRat *r, uint8_t second) {
    int16_t hx, hy;
    if (r->fallen || (!r->vx && !r->vy)) return;
    hx = r->vx/2; hy = r->vy/2;
    /* Two displacements sum to the original signed value, including odd
       negative speeds. Impulses at the halfway point affect the second half. */
    r->x += second ? r->vx-hx : hx;
    r->y += second ? r->vy-hy : hy;
}
static void substep(uint8_t second) {
    uint8_t pass, i, j, victims = 0;
    if (W.count == 2) {
        RBRat *one=&W.rats[0], *two=&W.rats[1];
        uint8_t pair_live=!one->fallen && !two->fallen;
        integrate_rat(one,second);
        integrate_rat(two,second);
        for (pass=0; pass<2; ++pass) {
            /* A solved static contact is idempotent. When the sole pair is
               disjoint after pass one, no body moved during the pair stage,
               so pass two and final static cleanup have an empty dirty set. */
            if (!pass || (pair_live && (W.contact_mask & 1u))) {
                if (!one->fallen) collide_static(one);
                if (!two->fallen) collide_static(two);
                if (pair_live) victims |= collide_pair(0,1);
            }
        }
        if (pair_live && (W.contact_mask & 1u)) {
            collide_static(one);
            collide_static(two);
        }
    } else {
        for (i=0; i<W.count; ++i) integrate_rat(&W.rats[i],second);
        for (pass=0; pass<2; ++pass) {
            for (i=0; i<W.count; ++i) if (!W.rats[i].fallen) collide_static(&W.rats[i]);
            for (i=0; i<W.count; ++i) {
                if (W.rats[i].fallen) continue;
                for (j=i+1; j<W.count; ++j)
                    if (!W.rats[j].fallen) victims |= collide_pair(i,j);
            }
        }
        for (i=0; i<W.count; ++i) if (!W.rats[i].fallen) collide_static(&W.rats[i]);
    }
    if (victims) steal(victims);
    drains();
    if (W.count==2) collect_two(); else collect();
}
/* 127/128 truncated toward zero = remove ceil(abs(v)/128). */
static int16_t drag(int16_t v) {
    if (v > 0) return v-(int16_t)(((uint16_t)v + RB_DRAG_DEN-1u)/RB_DRAG_DEN);
    if (v < 0) return v+(int16_t)(((uint16_t)(-v) + RB_DRAG_DEN-1u)/RB_DRAG_DEN);
    return 0;
}
uint8_t rb_step(uint8_t brake_edge) RB_BANKED {
    uint8_t i, resting = 1;
    clear_events();
    if (W.settled) return 1;
    if (brake_edge && !W.brake_used && !W.rats[W.active].fallen) {
        W.brake_used = 1;
        W.brake_left = RB_BRAKE_TICKS;
        W.events |= RB_EV_BRAKE;
    }
    substep(0);
    substep(1);
    for (i=0; i<W.count; ++i) {
        RBRat *r = &W.rats[i];
        if (r->fallen || (!r->vx && !r->vy)) continue;
        r->vx = drag(r->vx);
        r->vy = drag(r->vy);
        if (i == W.active && W.brake_left) {
            r->vx = r->vx * RB_BRAKE_NUM / RB_BRAKE_DEN;
            r->vy = r->vy * RB_BRAKE_NUM / RB_BRAKE_DEN;
        }
        if (magnitude(r->vx) <= RB_REST_SPEED && magnitude(r->vy) <= RB_REST_SPEED)
            r->vx = r->vy = 0;
        else resting = 0;
    }
    if (W.brake_left) --W.brake_left;
    W.rest = resting ? W.rest+1u : 0;
    ++W.tick;
    if (W.rest >= RB_REST_TICKS) W.settled = 1;
    else if (W.tick >= RB_WATCHDOG_TICKS) {
        rb_watchdog_state = W;
        W.watchdog = W.settled = 1;
        for (i=0; i<W.count; ++i) {
            RBRat *r = &W.rats[i];
            if (!r->fallen) {
                collide_static(r);
                r->vx = r->vy = 0;
            }
        }
    }
    return W.settled;
}

static uint8_t in_den(uint8_t i) {
    const RBRat *r = &W.rats[i];
    if (!i) return r->x >= FP(RB_DEN1_L) && r->x < FP(RB_DEN1_R) &&
                  r->y >= FP(RB_DEN1_T) && r->y < FP(RB_DEN1_B);
    return i == 1 && r->x >= FP(RB_DEN2_L) && r->x < FP(RB_DEN2_R) &&
           r->y >= FP(RB_DEN2_T) && r->y < FP(RB_DEN2_B);
}
static uint8_t respawn(uint8_t id) {
    const Point *home = homes[id & 1u];
    uint8_t x, y, j, px = 0, py = 0;
    uint16_t best = UINT16_MAX;
    RBRat *r = &W.rats[id];
    for (j=0; j<4; ++j) {
        x = home[j].x; y = home[j].y;
        if (placement_clear(x, y, 1)) {
            px = x; py = y;
            break;
        }
    }
    if (!px) {
        /* Row-major order retains the first (y,x) tie. Only examine
           candidates closer than the current best legal tile center. */
        for (y=12; y<RB_WALL_B; y+=8) for (x=12; x<RB_WALL_R; x+=8) {
            int16_t dx = (int16_t)x-home[0].x, dy = (int16_t)y-home[0].y;
            uint16_t d2 = (uint16_t)(dx*dx)+(uint16_t)(dy*dy);
            if (d2 < best && placement_clear(x,y,1)) { best=d2; px=x; py=y; }
        }
    }
    if (!px) return 0;
    r->x = FP(px); r->y = FP(py);
    r->vx = r->vy = 0;
    r->fallen = r->bag = 0;
    return 1;
}
void rb_resolve(void) RB_BANKED {
    uint8_t i, j, following, winner = RB_NONE, tied = 0;
    uint16_t highest = 0;
    if (!W.settled || W.resolved || W.spawn_fault) return;
    clear_events();
    W.target_reached = W.tie = 0;
    for (i=0; i<W.count; ++i) {
        RBRat *r = &W.rats[i];
        if (!r->fallen && r->bag && in_den(i)) {
            if (r->bank < RB_TARGET && r->bank+r->bag >= RB_TARGET) W.target_reached = 1;
            r->bank += r->bag;
            r->bag = 0;
            W.events |= RB_EV_BANK;
            W.bank_mask |= bits[i];
        }
    }
    following = next_id(W.active);
    i = following;
    for (j=0; j<W.count; ++j) {
        if (W.rats[i].fallen && !respawn(i)) {
            W.spawn_fault = 1;
            return;
        }
        i = next_id(i);
    }
    refill();
    ++W.turn;
    W.resolved = 1;
    if (W.turn == W.count) {
        for (i=0; i<W.count; ++i) {
            if (W.rats[i].bank > highest) {
                highest = W.rats[i].bank;
                winner = i;
                tied = 0;
            } else if (W.rats[i].bank == highest) tied = 1;
        }
        if (highest >= RB_TARGET) {
            if (tied) W.tie = 1;
            else { W.winner = winner; return; }
        }
        W.turn = 0;
        ++W.round;
    }
    W.active = following;
}

/* Clip the sampled ray to one axis-aligned slab. All divisions are
   nonnegative and the caller bounds the ray at 100 two-pixel samples. */
static uint8_t clip_axis(int16_t start, int16_t delta, int16_t lo, int16_t hi,
                         uint8_t *near, uint8_t *far) {
    int16_t entry, exit;
    uint16_t t, speed;
    if (!delta) return start>=lo && start<=hi;
    if (delta>0) { entry=lo-start; exit=hi-start; speed=(uint16_t)delta; }
    else { entry=start-hi; exit=start-lo; speed=(uint16_t)-delta; }
    if (exit<0) return 0;
    if (entry>0) {
        t=((uint16_t)entry+speed-1u)/speed;
        if (t>*far) return 0;
        if (t>*near) *near=(uint8_t)t;
    }
    t=(uint16_t)exit/speed;
    if (t<*near) return 0;
    if (t<*far) *far=(uint8_t)t;
    return 1;
}
uint8_t rb_guide(uint8_t *end_x, uint8_t *end_y) RB_BANKED {
    const RBRat *r=&W.rats[W.active];
    int16_t dx=2*(int16_t)cosine[r->angle], dy=2*(int16_t)cosine[(r->angle-16u)&63u];
    int16_t x, y;
    uint8_t i, limit=100, near=0, far, hit=0;
    clip_axis(r->x,dx,FP(RB_WALL_L)+R,FP(RB_WALL_R)-R,&near,&limit);
    clip_axis(r->y,dy,FP(RB_WALL_T)+R,FP(RB_WALL_B)-R,&near,&limit);
    near=1; far=limit;
    if (clip_axis(r->x,dx,FP(RB_BLOCK_L)-R,FP(RB_BLOCK_R)+R,&near,&far) &&
        clip_axis(r->y,dy,FP(RB_BLOCK_T)-R,FP(RB_BLOCK_B)+R,&near,&far)) {
        x=r->x+near*dx; y=r->y+near*dy;
        for (; near<=far; ++near) {
            if (!static_clear(x,y,R)) { limit=near-1u; break; }
            x+=dx; y+=dy;
        }
    }
    for (i=0; i<W.count; ++i) {
        const RBRat *other=&W.rats[i];
        if (i==W.active || other->fallen) continue;
        near=1; far=limit;
        if (clip_axis(r->x,dx,other->x-DIA,other->x+DIA,&near,&far) &&
            clip_axis(r->y,dy,other->y-DIA,other->y+DIA,&near,&far)) {
            x=r->x+near*dx-other->x; y=r->y+near*dy-other->y;
            for (; near<=far; ++near) {
                if (within(x,y,DIA)) { limit=near-1u; hit=1; break; }
                x+=dx; y+=dy;
            }
        }
    }
    *end_x=(uint8_t)((r->x+limit*dx)/RB_SCALE);
    *end_y=(uint8_t)((r->y+limit*dy)/RB_SCALE);
    return hit;
}

/* Fletcher-16, explicitly little-endian field order, no struct padding.
   Cosmetic/event fields omitted; watchdog & contact state included. */
static uint8_t sum_a, sum_b;
static void digest(uint8_t v) {
    uint16_t s = (uint16_t)sum_a+v;
    if (s>=255) s-=255;
    sum_a = (uint8_t)s;
    s += sum_b;
    if (s>=255) s-=255;
    sum_b = (uint8_t)s;
}
static void digest16(uint16_t v) { digest((uint8_t)v); digest((uint8_t)(v>>8)); }
uint16_t rb_checksum(void) RB_BANKED {
    uint8_t i;
    sum_a = sum_b = 0;
    digest(RB_SIM_VERSION); digest(W.count); digest(W.starter);
    digest(W.active); digest(W.turn); digest16(W.round); digest(W.winner);
    digest(W.tick); digest(W.brake_used); digest(W.brake_left); digest(W.stolen_mask);
    digest(W.rest); digest(W.watchdog); digest(W.cursor); digest(W.contact_mask);
    digest(W.settled); digest(W.resolved); digest(W.spawn_fault);
    for (i=0; i<W.count; ++i) {
        const RBRat *r = &W.rats[i];
        digest16((uint16_t)r->x); digest16((uint16_t)r->y);
        digest16((uint16_t)r->vx); digest16((uint16_t)r->vy);
        digest16(r->bank); digest(r->bag); digest(r->fallen); digest(r->angle); digest(r->power);
    }
    for (i=0; i<RB_SLOTS; ++i) {
        const RBPickup *p = &W.pickups[i];
        digest(p->live); digest(p->x); digest(p->y);
    }
    return (uint16_t)((uint16_t)sum_b*256u+sum_a);
}
