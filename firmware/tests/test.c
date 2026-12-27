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
    assert(op_present(&s, &display) && p.rows == 284 && !s.dirty && p.hash == 0xb97d00f4u);
    uint32_t first = p.hash;
    op_step(&s, OP_TICK, 999);
    assert(op_present(&s, &display) && p.calls == 1);
    op_step(&s, OP_TICK, 1000);
    assert(op_present(&s, &display) && p.hash != first);
    op_step(&s, OP_SLEEP, 1010);
    assert(op_present(&s, &display) && !p.powered && !p.rows);
    op_step(&s, OP_TICK, 5010);
    assert(op_present(&s, &display) && p.calls == 3);

    /* Golden frame hashes for timer status labels, action bar hints, and wake feedback. */
    assert(op_init(&s, 0, 36582));
    op_step(&s, OP_NEXT, 0);
    assert(op_present(&s, &display) && p.rows == 284 && p.hash == 0x8027df15u);
    op_step(&s, OP_SELECT, 0);
    op_step(&s, OP_TICK, 83000);
    op_step(&s, OP_SELECT, 83500); /* wake only -> wake hint active */
    assert(op_present(&s, &display) && p.rows == 284 && p.hash == 0x4efdf112u);
    op_step(&s, OP_TICK, 83500u + OP_WAKE_HINT_MS); /* wake hint expires -> RUNNING + PAUSE */
    assert(op_present(&s, &display) && p.rows == 284 && p.hash == 0x08df00f3u);
    op_step(&s, OP_SELECT, 83600u + OP_WAKE_HINT_MS); /* pause -> PAUSED + RESUME/RESET */
    assert(op_present(&s, &display) && p.rows == 284 && p.hash == 0xed23a264u);
    op_step(&s, OP_SELECT, 83700u + OP_WAKE_HINT_MS);
    op_step(&s, OP_TICK, 83700u + OP_WAKE_HINT_MS + 6000000u);
    op_step(&s, OP_SELECT, 83700u + OP_WAKE_HINT_MS + 6000001u); /* wake only at OP_TIMER_MAX */
    assert(!s.running && s.timer_ms == OP_TIMER_MAX);
    assert(op_present(&s, &display) && p.rows == 284 && p.hash == 0x7ef7bee2u);
    op_step(&s, OP_TICK, 83700u + OP_WAKE_HINT_MS + 6000001u + OP_WAKE_HINT_MS); /* LIMIT + RESET */
    assert(op_present(&s, &display) && p.rows == 284 && p.hash == 0xc2b05562u);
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

static void wake_hint(void) {
    OpState s;
    Probe p = {0};
    OpDisplay display = {&p, row, power};
    assert(op_init(&s, 0, 36582));
    assert(s.wake_hint_ms == 0u);
    assert(op_present(&s, &display) && !s.dirty);
    uint32_t normal_clock = p.hash;

    /* Sleep, then wake with OP_NEXT: wake-only, sets wake_hint_ms, changes rendered frame. */
    op_step(&s, OP_SLEEP, 100);
    assert(!s.awake && s.wake_hint_ms == 0u);
    assert(op_present(&s, &display) && !p.powered);
    op_step(&s, OP_NEXT, 200);
    assert(s.awake && s.page == OP_CLOCK && s.wake_hint_ms == OP_WAKE_HINT_MS && s.dirty);
    assert(op_present(&s, &display) && p.powered && !s.dirty);
    uint32_t wake_clock = p.hash;
    assert(wake_clock != normal_clock);

    /* Partial tick within the wake window decrements without dirtying the display. */
    op_step(&s, OP_TICK, 700);
    assert(s.wake_hint_ms == OP_WAKE_HINT_MS - 500u && !s.dirty);

    /* Expiration transitions wake_hint_ms to zero and marks dirty to repaint normal hints. */
    op_step(&s, OP_TICK, 2200);
    assert(s.wake_hint_ms == 0u && s.dirty);
    assert(op_present(&s, &display) && !s.dirty);

    /* Immediate dismissal on awake input (OP_NEXT switches page and clears wake hint). */
    op_step(&s, OP_SLEEP, 2300);
    op_step(&s, OP_SELECT, 2400);
    assert(s.awake && s.page == OP_CLOCK && s.wake_hint_ms == OP_WAKE_HINT_MS);
    op_step(&s, OP_NEXT, 2500);
    assert(s.page == OP_TIMER && s.wake_hint_ms == 0u && s.dirty);
    assert(op_present(&s, &display) && !s.dirty);

    /* Paused stopwatch: wake via OP_RESET does not reset timer; expiration repaints hints. */
    op_step(&s, OP_SELECT, 2600);
    op_step(&s, OP_SELECT, 3600);
    assert(!s.running && s.timer_ms == 1000u);
    assert(op_present(&s, &display) && !s.dirty);
    uint32_t paused_normal = p.hash;
    op_step(&s, OP_SLEEP, 3700);
    op_step(&s, OP_RESET, 3800);
    assert(s.awake && !s.running && s.timer_ms == 1000u && s.wake_hint_ms == OP_WAKE_HINT_MS);
    assert(op_present(&s, &display) && !s.dirty);
    uint32_t paused_wake = p.hash;
    assert(paused_wake != paused_normal);
    /* Paused timer_ms is static, so expiration alone must trigger dirty repaint. */
    op_step(&s, OP_TICK, 3800u + OP_WAKE_HINT_MS);
    assert(s.wake_hint_ms == 0u && s.dirty);
    assert(op_present(&s, &display) && p.hash == paused_normal);

    /* OP_SLEEP while wake_hint_ms is active clears it immediately. */
    op_step(&s, OP_SLEEP, 6000);
    op_step(&s, OP_SELECT, 6100);
    assert(s.wake_hint_ms == OP_WAKE_HINT_MS);
    op_step(&s, OP_SLEEP, 6200);
    assert(!s.awake && s.wake_hint_ms == 0u);
}

static void action_hints(void) {
    OpState s;
    Probe p = {0};
    OpDisplay display = {&p, row, power};
    assert(op_init(&s, 0, 0));
    op_step(&s, OP_NEXT, 0);
    assert(op_present(&s, &display));
    uint32_t idle_hash = p.hash;

    op_step(&s, OP_SELECT, 0);
    assert(op_present(&s, &display));
    uint32_t running_hash = p.hash;

    op_step(&s, OP_SELECT, 5000);
    assert(op_present(&s, &display));
    uint32_t paused_hash = p.hash;

    op_step(&s, OP_SELECT, 5000);
    op_step(&s, OP_TICK, 5000u + OP_TIMER_MAX);
    assert(!s.running && s.timer_ms == OP_TIMER_MAX);
    /* Wake after idle sleep, then expire wake hint to inspect max-state action bar. */
    op_step(&s, OP_SELECT, 5000u + OP_TIMER_MAX + 100u);
    op_step(&s, OP_TICK, 5000u + OP_TIMER_MAX + 100u + OP_WAKE_HINT_MS);
    assert(s.awake && s.wake_hint_ms == 0u);
    assert(op_present(&s, &display));
    uint32_t max_hash = p.hash;

    assert(idle_hash != running_hash);
    assert(running_hash != paused_hash);
    assert(paused_hash != max_hash);
    assert(idle_hash != max_hash);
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
        assert(s.wall_ms < 86400000u && s.timer_ms < 6000000u && s.idle_ms <= 15000u &&
               s.wake_hint_ms <= OP_WAKE_HINT_MS && (s.awake || s.wake_hint_ms == 0u));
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

int main(void) {
    invalid();
    rollover();
    sleep_wake();
    idle_timeout();
    stopwatch();
    presentation();
    retry();
    wake_hint();
    action_hints();
    sequence();
    puts("10 host checks passed");
    return EXIT_SUCCESS;
}
