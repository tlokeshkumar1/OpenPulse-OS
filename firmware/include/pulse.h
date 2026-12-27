#ifndef OPENPULSE_PULSE_H
#define OPENPULSE_PULSE_H
#include <stdbool.h>
#include <stdint.h>

/* Logical canvas, not a claim about the panel's native bus or pixel format. */
enum { OP_WIDTH = 240, OP_HEIGHT = 284 };
#define OP_TIMER_MAX 5999999u /* 99:59.999, then hold until reset */
typedef enum { OP_CLOCK, OP_TIMER } OpPage;
typedef enum { OP_TICK, OP_NEXT, OP_SELECT, OP_RESET, OP_SLEEP } OpEvent;
enum {
    OP_BAND_FULL = 1u << 0,
    OP_BAND_MAIN = 1u << 1,
    OP_BAND_BAR = 1u << 2,
    OP_BAND_FOOTER = 1u << 3
};

typedef struct {
    void *context;
    /* Consume pixels synchronously. Return false on failure. Never retain pixels. */
    bool (*write_row)(void *context, uint16_t y, const uint16_t *pixels, uint16_t count);
    bool (*power)(void *context, bool on);
} OpDisplay;

typedef struct {
    OpPage page;
    uint32_t previous_ms, idle_ms;
    uint32_t wall_ms, timer_ms;
    uint8_t dirty_bands;
    bool awake, running, dirty;
    bool power_known, presented_awake;
} OpState;

/* Caller supplies local time (seconds since midnight) and a wrapping monotonic tick. */
bool op_init(OpState *state, uint32_t tick_ms, uint32_t local_seconds);
void op_step(OpState *state, OpEvent event, uint32_t tick_ms);
bool op_present(OpState *state, const OpDisplay *display);
bool op_present_partial(OpState *state, const OpDisplay *display);
#endif
