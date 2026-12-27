#include "pulse.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    unsigned rows, calls, fail_row;
    bool powered, fail_power;
    uint32_t hash;
} Probe;

static bool power(void *ctx, bool on) {
    Probe *p = ctx;
    p->calls++;
    if (p->fail_power)
        return false;
    p->powered = on;
    p->rows = 0;
    p->hash = 2166136261u;
    return true;
}

static bool row(void *ctx, uint16_t y, const uint16_t *pixels, uint16_t width) {
    Probe *p = ctx;
    assert(p->powered && y == p->rows && y < OP_HEIGHT && width == OP_WIDTH);
    if (++p->rows == p->fail_row)
        return false;
    for (unsigned i = 0; i < width; i++)
        p->hash = (p->hash ^ pixels[i]) * 16777619u;
    return true;
}

static void invalid(void) {
    OpState s;
    assert(!op_init(NULL, 0, 0));
    assert(!op_init(&s, 0, 86400));
    assert(!op_set_idle_timeout(NULL, OP_IDLE_TIMEOUT_DEFAULT_MS));
    assert(!op_set_idle_timeout(NULL, OP_IDLE_TIMEOUT_OFF));
    assert(op_init(&s, 0, 0));
    assert(!op_present(&s, NULL));
    assert(!op_present(&s, &(OpDisplay){0}));
}

static void rollover(void) {
    OpState s;
    assert(op_init(&s, UINT32_MAX - 499u, 86399));
    op_step(&s, OP_TICK, 500);
    assert(s.wall_ms == 0 && s.idle_ms == 1000);
    op_step(&s, OP_TICK, 500 + 86400001);
    assert(s.wall_ms == 1 && !s.awake);
}

static void sleep_wake(void) {
    OpState s;
    assert(op_init(&s, 0, 0));
    op_step(&s, OP_TICK, 14999);
    assert(s.awake);
    op_step(&s, OP_TICK, 15000);
    assert(!s.awake);
    op_step(&s, OP_NEXT, 15001);
    assert(s.page == OP_CLOCK && s.awake);
    op_step(&s, OP_NEXT, 15002);
    assert(s.page == OP_TIMER);
}

static void stopwatch(void) {
    OpState s;
    assert(op_init(&s, 0, 0));
    op_step(&s, OP_NEXT, 0);
    op_step(&s, OP_SELECT, 10);
    op_step(&s, OP_RESET, 1000);
    assert(s.running && s.timer_ms == 990);
    op_step(&s, OP_SLEEP, 1010);
    op_step(&s, OP_SELECT, 2100);
    assert(s.running && s.timer_ms == 2090);
    op_step(&s, OP_SELECT, 2110);
    op_step(&s, OP_TICK, 5010);
    assert(!s.running && s.timer_ms == 2100);
    op_step(&s, OP_RESET, 5020);
    assert(!s.running && s.timer_ms == 0);
    op_step(&s, OP_SELECT, 5030);
    op_step(&s, OP_TICK, UINT32_MAX);
    assert(!s.running && s.timer_ms == 5999999u);
}

static void presentation(void) {
    OpState s;
    Probe p = {0};
    OpDisplay display = {&p, row, power};
    assert(op_init(&s, 0, 36582));
    assert(op_present(&s, &display) && p.rows == 284 && !s.dirty);
    uint32_t first = p.hash;
    op_step(&s, OP_TICK, 999);
    assert(op_present(&s, &display) && p.calls == 1);
    op_step(&s, OP_TICK, 1000);
    assert(op_present(&s, &display) && p.hash != first);
    op_step(&s, OP_SLEEP, 1010);
    assert(op_present(&s, &display) && !p.powered && !p.rows);
    op_step(&s, OP_TICK, 5010);
    assert(op_present(&s, &display) && p.calls == 3);
}

static void retry(void) {
    OpState s;
    Probe p = {.fail_power = true, .fail_row = 128};
    OpDisplay display = {&p, row, power};
    assert(op_init(&s, 0, 0));
    assert(!op_present(&s, &display) && s.dirty && !p.rows);
    p.fail_power = false;
    assert(!op_present(&s, &display) && s.dirty && p.rows == 128);
    p.fail_row = 0;
    assert(op_present(&s, &display) && !s.dirty && p.rows == 284);
}

static void sequence(void) {
    OpState s;
    Probe p = {0};
    OpDisplay display = {&p, row, power};
    uint32_t x = 11, t = 0;
    assert(op_init(&s, t, 0));
    for (int i = 0; i < 2000; ++i) {
        x = x * 1664525u + 1013904223u;
        t += x % 18000u;
        op_step(&s, (OpEvent)(x % 5u), t);
        assert(s.wall_ms < 86400000u && s.timer_ms < 6000000u && s.idle_ms <= 15000u);
        if (i % 10 == 0)
            assert(op_present(&s, &display));
    }
}

static void idle_timeout(void) {
    OpState s;
    assert(op_init(&s, 0, 0));
    assert(s.idle_timeout_ms == OP_IDLE_TIMEOUT_DEFAULT_MS);

    /* Disabled auto-sleep stays awake across ticks and rollover, while honoring OP_SLEEP. */
    assert(op_set_idle_timeout(&s, OP_IDLE_TIMEOUT_OFF));
    assert(s.idle_timeout_ms == 0u && s.idle_ms == 0u);
    op_step(&s, OP_TICK, 300000u);
    assert(s.awake && s.idle_ms == 0u);
    op_step(&s, OP_TICK, UINT32_MAX - 100u);
    op_step(&s, OP_TICK, 50000u);
    assert(s.awake && s.idle_ms == 0u);
    op_step(&s, OP_SLEEP, 50010u);
    assert(!s.awake);
    op_step(&s, OP_NEXT, 50020u);
    assert(s.awake && s.page == OP_CLOCK);

    /* Extended 10x timeout (150000 ms) remains awake until 150000 ms. */
    assert(op_set_idle_timeout(&s, 150000u));
    assert(s.idle_timeout_ms == 150000u && s.idle_ms == 0u);
    op_step(&s, OP_TICK, 50020u + 149999u);
    assert(s.awake && s.idle_ms == 149999u);
    op_step(&s, OP_TICK, 50020u + 150000u);
    assert(!s.awake && s.idle_ms == 150000u);

    /* Lowering timeout below accumulated idle_ms resets idle_ms without underflow or early sleep. */
    op_step(&s, OP_NEXT, 200030u);
    assert(s.awake && s.idle_ms == 0u);
    op_step(&s, OP_TICK, 210030u);
    assert(s.awake && s.idle_ms == 10000u);
    assert(op_set_idle_timeout(&s, 5000u));
    assert(s.idle_ms == 0u);
    op_step(&s, OP_TICK, 215029u);
    assert(s.awake && s.idle_ms == 4999u);
    op_step(&s, OP_TICK, 215030u);
    assert(!s.awake && s.idle_ms == 5000u);

    /* UINT32_MAX timeout works without integer overflow. */
    op_step(&s, OP_NEXT, 0u);
    assert(op_set_idle_timeout(&s, UINT32_MAX));
    op_step(&s, OP_TICK, UINT32_MAX - 1u);
    assert(s.awake && s.idle_ms == UINT32_MAX - 1u);
    op_step(&s, OP_TICK, UINT32_MAX);
    assert(!s.awake && s.idle_ms == UINT32_MAX);
}

typedef struct {
    uint16_t pixels[OP_HEIGHT][OP_WIDTH];
    unsigned rows, power_calls, fail_row;
    bool powered, fail_power;
} Canvas;

static bool canvas_power(void *ctx, bool on) {
    Canvas *c = ctx;
    c->power_calls++;
    if (c->fail_power)
        return false;
    c->powered = on;
    return true;
}

static bool canvas_row(void *ctx, uint16_t y, const uint16_t *pixels, uint16_t width) {
    Canvas *c = ctx;
    assert(c->powered && y < OP_HEIGHT && width == OP_WIDTH);
    c->rows++;
    if (c->fail_row && c->rows == c->fail_row)
        return false;
    memcpy(c->pixels[y], pixels, sizeof(uint16_t) * width);
    return true;
}

static void assert_canvas_parity(const OpState *s, const Canvas *partial) {
    OpState ref = *s;
    Canvas full = {0};
    OpDisplay ref_display = {&full, canvas_row, canvas_power};
    ref.dirty = true;
    ref.dirty_bands = OP_BAND_FULL;
    ref.power_known = false;
    assert(op_present(&ref, &ref_display));
    assert(partial->powered == full.powered);
    if (s->awake)
        assert(memcmp(partial->pixels, full.pixels, sizeof full.pixels) == 0);
}

static void ignored_buttons(void) {
    OpState s;
    Canvas c = {0};
    OpDisplay display = {&c, canvas_row, canvas_power};

    /* 1 & 2: OP_SELECT and OP_RESET on OP_CLOCK while awake */
    assert(op_init(&s, 0, 10 * 3600u + 9 * 60u + 42u));
    assert(op_present_partial(&s, &display));
    c.rows = 0;
    c.power_calls = 0;

    op_step(&s, OP_TICK, 50);
    assert(s.idle_ms == 50 && !s.dirty);
    op_step(&s, OP_SELECT, 50);
    assert(s.idle_ms == 0 && !s.dirty && s.dirty_bands == 0);
    assert(op_present_partial(&s, &display) && c.rows == 0 && c.power_calls == 0);

    op_step(&s, OP_TICK, 100);
    assert(s.idle_ms == 50 && !s.dirty);
    op_step(&s, OP_RESET, 100);
    assert(s.idle_ms == 0 && !s.dirty && s.dirty_bands == 0);
    assert(op_present_partial(&s, &display) && c.rows == 0 && c.power_calls == 0);

    /* 3: OP_RESET on stopped OP_TIMER when timer_ms == 0 */
    op_step(&s, OP_NEXT, 100);
    assert(op_present_partial(&s, &display));
    c.rows = 0;
    c.power_calls = 0;
    op_step(&s, OP_TICK, 150);
    assert(s.idle_ms == 50 && !s.dirty);
    op_step(&s, OP_RESET, 150);
    assert(s.idle_ms == 0 && !s.dirty && s.dirty_bands == 0);
    assert(op_present_partial(&s, &display) && c.rows == 0 && c.power_calls == 0);

    /* 4: OP_RESET on running OP_TIMER */
    op_step(&s, OP_SELECT, 150);
    assert(s.running && op_present_partial(&s, &display));
    c.rows = 0;
    c.power_calls = 0;
    op_step(&s, OP_TICK, 200);
    assert(s.idle_ms == 50 && !s.dirty);
    op_step(&s, OP_RESET, 200);
    assert(s.running && s.idle_ms == 0 && !s.dirty && s.dirty_bands == 0);
    assert(op_present_partial(&s, &display) && c.rows == 0 && c.power_calls == 0);

    /* 5: OP_SELECT on OP_TIMER stopped at OP_TIMER_MAX */
    op_step(&s, OP_TICK, 200u + OP_TIMER_MAX);
    op_step(&s, OP_NEXT, 200u + OP_TIMER_MAX); /* wake */
    assert(!s.running && s.timer_ms == OP_TIMER_MAX && s.awake);
    assert(op_present_partial(&s, &display));
    c.rows = 0;
    c.power_calls = 0;
    op_step(&s, OP_TICK, 250u + OP_TIMER_MAX);
    assert(s.idle_ms == 50 && !s.dirty);
    op_step(&s, OP_SELECT, 250u + OP_TIMER_MAX);
    assert(!s.running && s.idle_ms == 0 && !s.dirty && s.dirty_bands == 0);
    assert(op_present_partial(&s, &display) && c.rows == 0 && c.power_calls == 0);
}

static void partial_parity(void) {
    OpState s;
    Canvas c = {0};
    OpDisplay display = {&c, canvas_row, canvas_power};

    assert(op_init(&s, 0, 10 * 3600u + 9 * 60u + 55u));
    assert(!op_present_partial(NULL, &display));
    assert(!op_present_partial(&s, NULL));
    assert(!op_present_partial(&s, &(OpDisplay){0}));

    /* Initial full present */
    assert(op_present_partial(&s, &display));
    assert(c.power_calls == 1 && c.rows == 284 && !s.dirty && s.dirty_bands == 0);
    assert_canvas_parity(&s, &c);

    /* 10 seconds of 1 Hz clock ticks crossing a minute boundary */
    c.rows = 0;
    c.power_calls = 0;
    uint32_t t = 0;
    for (int i = 0; i < 10; ++i) {
        t += 1000u;
        op_step(&s, OP_TICK, t);
        assert(op_present_partial(&s, &display));
        assert_canvas_parity(&s, &c);
    }
    assert(c.power_calls == 0 && c.rows == 437 && c.rows <= 500);

    /* Switch to stopwatch */
    c.rows = 0;
    c.power_calls = 0;
    op_step(&s, OP_NEXT, t);
    assert(op_present_partial(&s, &display));
    assert(c.power_calls == 0 && c.rows == 284);
    assert_canvas_parity(&s, &c);

    /* Start stopwatch and run 10 seconds at 10 Hz (100 ticks) */
    op_step(&s, OP_SELECT, t);
    assert(op_present_partial(&s, &display));
    assert_canvas_parity(&s, &c);

    c.rows = 0;
    c.power_calls = 0;
    unsigned bar_only_ticks = 0;
    for (int i = 0; i < 100; ++i) {
        unsigned before = c.rows;
        t += 100u;
        op_step(&s, OP_TICK, t);
        assert(op_present_partial(&s, &display));
        if (c.rows - before == 14u)
            bar_only_ticks++;
        assert_canvas_parity(&s, &c);
    }
    assert(c.power_calls == 0 && bar_only_ticks == 90 && c.rows == 2170 && c.rows <= 2264);

    /* Sub-100ms pause, resume, pause, reset, and OP_TIMER_MAX parity */
    t += 50u;
    op_step(&s, OP_TICK, t);
    assert(!s.dirty);
    op_step(&s, OP_SELECT, t); /* pause at .050s */
    assert(op_present_partial(&s, &display));
    assert_canvas_parity(&s, &c);

    op_step(&s, OP_RESET, t); /* reset non-zero */
    assert(op_present_partial(&s, &display));
    assert_canvas_parity(&s, &c);

    /* Sleep and wake cycles */
    c.rows = 0;
    c.power_calls = 0;
    op_step(&s, OP_SLEEP, t);
    assert(op_present_partial(&s, &display));
    assert(c.power_calls == 1 && !c.powered && c.rows == 0);

    t += 3000u;
    op_step(&s, OP_TICK, t);
    assert(op_present_partial(&s, &display));
    assert(c.power_calls == 1 && c.rows == 0);

    t += 10u;
    op_step(&s, OP_SELECT, t); /* wake only */
    assert(op_present_partial(&s, &display));
    assert(c.power_calls == 2 && c.powered && c.rows == 284);
    assert_canvas_parity(&s, &c);

    /* Sleep and wake before presenting skips redundant power toggle */
    c.rows = 0;
    c.power_calls = 0;
    op_step(&s, OP_SLEEP, t);
    op_step(&s, OP_SELECT, t + 100u);
    assert(op_present_partial(&s, &display));
    assert(c.power_calls == 0 && c.powered && c.rows == 284);
    assert_canvas_parity(&s, &c);
}

static void partial_retry(void) {
    OpState s;
    Canvas c = {0};
    OpDisplay display = {&c, canvas_row, canvas_power};

    assert(op_init(&s, 0, 0));
    assert(op_present_partial(&s, &display));

    /* Trigger a partial band update (bar + footer), fail mid-band */
    c.rows = 0;
    c.power_calls = 0;
    c.fail_row = 5;
    op_step(&s, OP_TICK, 1000);
    assert(!op_present_partial(&s, &display));
    assert(s.dirty && s.dirty_bands == OP_BAND_FULL && !s.power_known && c.rows == 5);

    /* Fail power on retry */
    c.rows = 0;
    c.power_calls = 0;
    c.fail_row = 0;
    c.fail_power = true;
    assert(!op_present_partial(&s, &display));
    assert(s.dirty && s.dirty_bands == OP_BAND_FULL && !s.power_known && c.power_calls == 1 &&
           c.rows == 0);

    /* Clean full retry recovers power and all 284 rows */
    c.rows = 0;
    c.power_calls = 0;
    c.fail_power = false;
    assert(op_present_partial(&s, &display));
    assert(!s.dirty && s.dirty_bands == 0 && s.power_known && c.power_calls == 1 && c.rows == 284);
    assert_canvas_parity(&s, &c);
}

static void partial_sequence(void) {
    OpState s;
    Canvas c = {0};
    OpDisplay display = {&c, canvas_row, canvas_power};
    uint32_t x = 11, t = 0;
    assert(op_init(&s, t, 0));
    assert(op_present_partial(&s, &display));
    assert_canvas_parity(&s, &c);
    for (int i = 0; i < 2000; ++i) {
        x = x * 1664525u + 1013904223u;
        t += x % 18000u;
        op_step(&s, (OpEvent)(x % 5u), t);
        if (i % 10 == 0) {
            bool was_dirty = s.dirty;
            assert(op_present_partial(&s, &display));
            if (was_dirty)
                assert_canvas_parity(&s, &c);
        }
    }
}

int main(void) {
    invalid();
    rollover();
    sleep_wake();
    idle_timeout();
    stopwatch();
    presentation();
    retry();
    sequence();
    ignored_buttons();
    partial_parity();
    partial_retry();
    partial_sequence();
    puts("12 host checks passed");
    return EXIT_SUCCESS;
}
