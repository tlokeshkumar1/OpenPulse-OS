#include "pulse.h"

#define DAY_MS 86400000u

bool op_init(OpState *s, uint32_t tick_ms, uint32_t seconds) {
    if (!s || seconds >= 86400u)
        return false;
    *s = (OpState){.previous_ms = tick_ms,
                   .idle_timeout_ms = OP_IDLE_TIMEOUT_DEFAULT_MS,
                   .wall_ms = seconds * 1000u,
                   .dirty_bands = OP_BAND_FULL,
                   .awake = true,
                   .dirty = true};
    return true;
}

bool op_set_idle_timeout(OpState *s, uint32_t timeout_ms) {
    if (!s)
        return false;
    s->idle_timeout_ms = timeout_ms;
    s->idle_ms = 0;
    return true;
}

static uint32_t advance(uint32_t value, uint32_t delta, uint32_t limit) {
    if (value >= limit)
        return limit;
    return delta >= limit - value ? limit : value + delta;
}

static void mark_dirty(OpState *s, unsigned bands) {
    s->dirty_bands = (uint8_t)(s->dirty_bands | bands);
    s->dirty = true;
}

void op_step(OpState *s, OpEvent event, uint32_t tick_ms) {
    uint32_t delta = tick_ms - s->previous_ms;
    uint32_t old_wall = s->wall_ms, old_timer = s->timer_ms;
    bool was_awake = s->awake;
    s->previous_ms = tick_ms;
    s->wall_ms = (s->wall_ms + delta % DAY_MS) % DAY_MS;
    if (s->running) {
        s->timer_ms = advance(s->timer_ms, delta, OP_TIMER_MAX);
        if (s->timer_ms == OP_TIMER_MAX) {
            s->running = false;
            if (s->awake && s->page == OP_TIMER)
                mark_dirty(s, OP_BAND_BAR | OP_BAND_FOOTER);
        }
    }
    if (s->idle_timeout_ms != OP_IDLE_TIMEOUT_OFF) {
        s->idle_ms = advance(s->idle_ms, delta, s->idle_timeout_ms);
        if (s->idle_ms >= s->idle_timeout_ms)
            s->awake = false;
    }
    if (event == OP_SLEEP)
        s->awake = false;
    if (event == OP_NEXT || event == OP_SELECT || event == OP_RESET) {
        if (s->awake) {
            if (event == OP_NEXT) {
                s->page = s->page == OP_CLOCK ? OP_TIMER : OP_CLOCK;
                mark_dirty(s, OP_BAND_FULL);
            } else if (s->page == OP_TIMER) {
                if (event == OP_SELECT && s->timer_ms < OP_TIMER_MAX) {
                    s->running = !s->running;
                    mark_dirty(s, OP_BAND_BAR | OP_BAND_FOOTER);
                }
                if (event == OP_RESET && !s->running && s->timer_ms > 0) {
                    s->timer_ms = 0;
                    mark_dirty(s, OP_BAND_BAR | OP_BAND_FOOTER);
                }
            }
        }
        /* Consume the first event after sleep only as a wake request. */
        s->idle_ms = 0;
        s->awake = true;
    }
    if (was_awake != s->awake) {
        mark_dirty(s, OP_BAND_FULL);
    } else if (s->awake) {
        if (s->page == OP_CLOCK) {
            if (s->wall_ms / 1000u != old_wall / 1000u) {
                unsigned bands = OP_BAND_BAR | OP_BAND_FOOTER;
                if (s->wall_ms / 60000u != old_wall / 60000u)
                    bands |= OP_BAND_MAIN;
                mark_dirty(s, bands);
            }
        } else {
            if (s->timer_ms / 100u != old_timer / 100u) {
                unsigned bands = OP_BAND_BAR;
                if (s->timer_ms / 1000u != old_timer / 1000u)
                    bands |= OP_BAND_MAIN;
                mark_dirty(s, bands);
            }
        }
    }
}
