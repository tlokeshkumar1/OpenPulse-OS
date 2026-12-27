#include "pulse.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>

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
    assert(op_present(&s, &display) && p.rows == 284 && !s.dirty && p.hash == 0xd8be8c0du);
    uint32_t first = p.hash;
    op_step(&s, OP_TICK, 999);
    assert(op_present(&s, &display) && p.calls == 1);
    op_step(&s, OP_TICK, 1000);
    assert(op_present(&s, &display) && p.hash != first);
    op_step(&s, OP_SLEEP, 1010);
    assert(op_present(&s, &display) && !p.powered && !p.rows);
    op_step(&s, OP_TICK, 5010);
    assert(op_present(&s, &display) && p.calls == 3);

    /* Golden frame hashes for timer action labels: START, PAUSE (01:23.0), RESUME, RESET. */
    assert(op_init(&s, 0, 36582));
    op_step(&s, OP_NEXT, 0);
    assert(op_present(&s, &display) && p.rows == 284 && p.hash == 0x6c634f89u);
    op_step(&s, OP_SELECT, 0);
    op_step(&s, OP_TICK, 83000);
    op_step(&s, OP_SELECT, 83500); /* wake only */
    assert(op_present(&s, &display) && p.rows == 284 && p.hash == 0xb3b29bd5u);
    op_step(&s, OP_SELECT, 83600); /* pause -> RESUME */
    assert(op_present(&s, &display) && p.rows == 284 && p.hash == 0x58386089u);
    op_step(&s, OP_SELECT, 83700);
    op_step(&s, OP_TICK, 83700u + 6000000u);
    op_step(&s, OP_SELECT, 83700u + 6000001u); /* wake only at OP_TIMER_MAX -> RESET */
    assert(!s.running && s.timer_ms == OP_TIMER_MAX);
    assert(op_present(&s, &display) && p.rows == 284 && p.hash == 0x34704b75u);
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

int main(void) {
    invalid();
    rollover();
    sleep_wake();
    stopwatch();
    presentation();
    retry();
    sequence();
    puts("7 host checks passed");
    return EXIT_SUCCESS;
}
