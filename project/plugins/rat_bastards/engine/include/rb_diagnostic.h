#ifndef RB_DIAGNOSTIC_H
#define RB_DIAGNOSTIC_H
#include "rb_sim.h"

/* Title-only bench. Overwrites the inactive match and returns its
 * canonical state checksum after contact, theft, rest, and banking. */
uint16_t rb_diagnostic(void) RB_BANKED;
#endif
