#include "pulse.h"

#define DAY_MS 86400000u

bool op_init(OpState *s, uint32_t tick_ms, uint32_t seconds) {
    if (!s || seconds >= 86400u)
        return false;
    *s = (OpState){.previous_ms = tick_ms,
                   .idle_timeout_ms = OP_IDLE_TIMEOUT_DEFAULT_MS,
                   .wall_ms = seconds * 1000u,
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

void op_step(OpState *s, OpEvent event, uint32_t tick_ms) {
    uint32_t delta = tick_ms - s->previous_ms;
    uint32_t old_wall = s->wall_ms, old_timer = s->timer_ms;
    bool was_awake = s->awake;
    bool had_wake_hint = s->wake_hint_ms > 0u;
    s->previous_ms = tick_ms;
    s->wall_ms = (s->wall_ms + delta % DAY_MS) % DAY_MS;
    if (s->running) {
        s->timer_ms = advance(s->timer_ms, delta, OP_TIMER_MAX);
        if (s->timer_ms == OP_TIMER_MAX) {
            s->running = false;
            if (s->awake && s->page == OP_TIMER)
                s->dirty = true;
        }
    }
    s->wake_hint_ms = delta >= s->wake_hint_ms ? 0u : s->wake_hint_ms - delta;
    if (s->idle_timeout_ms != OP_IDLE_TIMEOUT_OFF) {
        s->idle_ms = advance(s->idle_ms, delta, s->idle_timeout_ms);
        if (s->idle_ms >= s->idle_timeout_ms)
            s->awake = false;
    }
    if (event == OP_SLEEP)
        s->awake = false;
    if (!s->awake)
        s->wake_hint_ms = 0u;
    if (event == OP_NEXT || event == OP_SELECT || event == OP_RESET) {
        if (s->awake) {
            if (event == OP_NEXT) {
                s->page = s->page == OP_CLOCK ? OP_TIMER : OP_CLOCK;
            } else if (s->page == OP_TIMER) {
                if (event == OP_SELECT && s->timer_ms < OP_TIMER_MAX)
                    s->running = !s->running;
                if (event == OP_RESET && !s->running)
                    s->timer_ms = 0;
            }
            s->wake_hint_ms = 0u;
        } else {
            s->wake_hint_ms = OP_WAKE_HINT_MS;
        }
        /* Consume the first event after sleep only as a wake request. */
        s->idle_ms = 0;
        s->awake = true;
        s->dirty = true;
    }
    if (was_awake != s->awake ||
        (s->awake &&
         ((had_wake_hint && s->wake_hint_ms == 0u) ||
          (s->page == OP_CLOCK ? s->wall_ms / 1000u != old_wall / 1000u
                               : s->timer_ms / 100u != old_timer / 100u))))
        s->dirty = true;
}
