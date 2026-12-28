/* SPDX-License-Identifier: BSD-2-Clause-Patent */
#ifndef TB371FC_BUTTONS_CORE_H
#define TB371FC_BUTTONS_CORE_H
#include <stdint.h>

/* Target FDT: SID0 PON@800 power/resin; SID0 GPIO6@c500 active-low. */
#define TB_BUTTON_PON_PPID 0x008u
#define TB_BUTTON_GPIO_PPID 0x0c5u
#define TB_BUTTON_RT_STS 0x10u
/* NativeHidInput Consumer report2: Home bit0 is never generated here. */
#define TB_BUTTON_POWER 2u
#define TB_BUTTON_VOLUME_UP 4u
#define TB_BUTTON_VOLUME_DOWN 8u
static inline uint32_t tb_buttons_decode(uint8_t pon, uint8_t gpio) {
    return ((pon & 1u) ? TB_BUTTON_POWER : 0u) |
           ((pon & 2u) ? TB_BUTTON_VOLUME_DOWN : 0u) |
           ((gpio & 1u) ? 0u : TB_BUTTON_VOLUME_UP);
}
struct TbButtonsDebounce {uint32_t stable, candidate; unsigned seen;};
/* Three 10ms samples require at least20ms stable, exceeding DT's15ms. */
static inline int tb_buttons_step(struct TbButtonsDebounce *d, uint32_t mask) {
    if (mask != d->candidate) {d->candidate = mask; d->seen = 1;}
    else if (d->seen < 3) ++d->seen;
    if (d->seen < 3 || d->stable == d->candidate) return 0;
    d->stable = d->candidate;
    return 1;
}

/* Power long-press shutdown chord, ported from Denis0x00/UniXNU-j716f's
 * package/input/J716fButtonsCore.h (same iPadOS 17.7.11 + home-button-type=2).
 * At 10 ms polling: <450 ms tap -> clean 150 ms Power pulse; >=450 ms hold ->
 * Power|VolumeUp chord for >=1700 ms so "Slide to Power Off" opens cleanly. */
#define TB_BUTTON_POWER_HOLD_TICKS 45u
#define TB_BUTTON_POWER_TAP_PULSE_TICKS 15u
#define TB_BUTTON_POWER_CHORD_MIN_TICKS 170u

enum tb_buttons_power_hold_state {
    TB_BTN_PH_IDLE = 0,
    TB_BTN_PH_PENDING = 1,
    TB_BTN_PH_TAP_PULSE = 2,
    TB_BTN_PH_CHORD_HOLD = 3,
};

struct tb_buttons_power_hold {
    uint8_t state;
    uint32_t ticks;
    uint32_t chord_triggers;
};

static inline uint32_t tb_buttons_power_hold_step(struct tb_buttons_power_hold *s,
                                                   uint32_t phys_mask, int enabled) {
    if (!enabled) {
        s->state = TB_BTN_PH_IDLE;
        s->ticks = 0u;
        return phys_mask;
    }
    switch (s->state) {
    case TB_BTN_PH_IDLE:
        if (phys_mask == TB_BUTTON_POWER) {
            s->state = TB_BTN_PH_PENDING;
            s->ticks = 1u;
            return 0u;
        }
        return phys_mask;
    case TB_BTN_PH_PENDING:
        if (phys_mask == 0u) {
            s->state = TB_BTN_PH_TAP_PULSE;
            s->ticks = TB_BUTTON_POWER_TAP_PULSE_TICKS;
            return TB_BUTTON_POWER;
        }
        if (phys_mask != TB_BUTTON_POWER) {
            s->state = TB_BTN_PH_IDLE;
            s->ticks = 0u;
            return phys_mask;
        }
        if (s->ticks < TB_BUTTON_POWER_HOLD_TICKS) ++s->ticks;
        if (s->ticks >= TB_BUTTON_POWER_HOLD_TICKS) {
            s->state = TB_BTN_PH_CHORD_HOLD;
            s->ticks = 1u;
            ++s->chord_triggers;
            return TB_BUTTON_POWER | TB_BUTTON_VOLUME_UP;
        }
        return 0u;
    case TB_BTN_PH_TAP_PULSE:
        if (phys_mask & ~TB_BUTTON_POWER) {
            s->state = TB_BTN_PH_IDLE;
            s->ticks = 0u;
            return phys_mask;
        }
        if (s->ticks > 1u) { --s->ticks; return TB_BUTTON_POWER; }
        s->state = TB_BTN_PH_IDLE;
        s->ticks = 0u;
        return 0u;
    case TB_BTN_PH_CHORD_HOLD:
        if (s->ticks < TB_BUTTON_POWER_CHORD_MIN_TICKS) {
            ++s->ticks;
            return TB_BUTTON_POWER | TB_BUTTON_VOLUME_UP | (phys_mask & TB_BUTTON_VOLUME_DOWN);
        }
        if (phys_mask & TB_BUTTON_POWER)
            return TB_BUTTON_POWER | TB_BUTTON_VOLUME_UP | (phys_mask & TB_BUTTON_VOLUME_DOWN);
        s->state = TB_BTN_PH_IDLE;
        s->ticks = 0u;
        return phys_mask;
    default:
        s->state = TB_BTN_PH_IDLE;
        s->ticks = 0u;
        return phys_mask;
    }
}
#endif
