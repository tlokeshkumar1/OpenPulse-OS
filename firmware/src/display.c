#include "pulse.h"

enum {
    INK = 0x0842,
    WHITE = 0xf7df,
    MINT = 0x3fd6,
    DIM = 0x21a8,
    GRAY = 0x9d38,
    AMBER = 0xfd67
};
typedef struct {
    uint16_t pixels[OP_WIDTH];
    int y;
} Row;

/* A compact, fixed set of 5x7 glyphs. Rows are packed MSB-left. */
static const uint8_t letters[26][7] = {
    ['A' - 'A'] = {14, 17, 17, 31, 17, 17, 17}, ['C' - 'A'] = {15, 16, 16, 16, 16, 16, 15},
    ['E' - 'A'] = {31, 16, 16, 30, 16, 16, 31}, ['H' - 'A'] = {17, 17, 17, 31, 17, 17, 17},
    ['I' - 'A'] = {14, 4, 4, 4, 4, 4, 14},      ['L' - 'A'] = {16, 16, 16, 16, 16, 16, 31},
    ['M' - 'A'] = {17, 27, 21, 21, 17, 17, 17}, ['N' - 'A'] = {17, 25, 25, 21, 19, 19, 17},
    ['O' - 'A'] = {14, 17, 17, 17, 17, 17, 14}, ['P' - 'A'] = {30, 17, 17, 30, 16, 16, 16},
    ['R' - 'A'] = {30, 17, 17, 30, 20, 18, 17}, ['S' - 'A'] = {15, 16, 16, 14, 1, 1, 30},
    ['T' - 'A'] = {31, 4, 4, 4, 4, 4, 4},       ['U' - 'A'] = {17, 17, 17, 17, 17, 17, 14},
    ['W' - 'A'] = {17, 17, 17, 21, 21, 21, 10}};

static void bar(Row *r, int x, int y, int w, int h, uint16_t color) {
    if (r->y < y || r->y >= y + h)
        return;
    for (int i = x < 0 ? 0 : x; i < x + w && i < OP_WIDTH; ++i)
        r->pixels[i] = color;
}

static void label(Row *r, int y, const char *text, uint16_t color) {
    if (r->y < y || r->y >= y + 14)
        return;
    int length = 0;
    while (text[length])
        ++length;
    int x = (OP_WIDTH - length * 14 + 4) / 2;
    for (; *text; ++text, x += 14) {
        if (*text < 'A' || *text > 'Z')
            continue;
        unsigned bits = letters[*text - 'A'][(r->y - y) / 2];
        for (int i = 0; i < 5; ++i)
            if (bits & (16u >> i))
                bar(r, x + 2 * i, y, 2, 14, color);
    }
}

/* Seven segments ordered clockwise from the top, then the middle. */
static void digit(Row *r, int x, int y, unsigned n, int u, uint16_t color) {
    static const uint8_t mask[10] = {63, 6, 91, 79, 102, 109, 125, 7, 127, 111};
    static const uint8_t rects[7][4] = {{1, 0, 4, 1}, {5, 1, 1, 4}, {5, 6, 1, 4}, {1, 10, 4, 1},
                                        {0, 6, 1, 4}, {0, 1, 1, 4}, {1, 5, 4, 1}};
    for (int i = 0; i < 7; ++i) {
        if (!(mask[n] & (1u << i)))
            continue;
        const uint8_t *b = rects[i];
        bar(r, x + b[0] * u, y + b[1] * u, b[2] * u, b[3] * u, color);
    }
}

static void compose(Row *r, const OpState *s) {
    bool clock = s->page == OP_CLOCK;
    uint16_t accent = clock ? MINT : AMBER;
    unsigned seconds = (clock ? s->wall_ms : s->timer_ms) / 1000u;
    unsigned left = clock ? seconds / 3600u : seconds / 60u;
    unsigned right = clock ? seconds / 60u % 60u : seconds % 60u;
    unsigned fraction = clock ? seconds % 60u : s->timer_ms % 1000u * 60u / 1000u;

    bar(r, 0, 0, 240, 284, INK);
    for (int i = 0; i < 5; ++i) {
        static const int heights[] = {6, 16, 28, 14, 8};
        bar(r, 102 + 8 * i, 31 - heights[i] / 2, 5, heights[i], accent);
    }
    label(r, 56, clock ? "OPENPULSE" : "STOPWATCH", accent);
    digit(r, 23, 94, left / 10, 7, WHITE);
    digit(r, 73, 94, left % 10, 7, WHITE);
    bar(r, 117, 114, 6, 7, accent);
    bar(r, 117, 144, 6, 7, accent);
    digit(r, 126, 94, right / 10, 7, accent);
    digit(r, 176, 94, right % 10, 7, accent);
    for (unsigned i = 0; i < 60; ++i) {
        int height = i % 5 == 0 ? 14 : 8;
        bar(r, 31 + 3 * (int)i, 201 - height, 2, height, i <= fraction ? accent : DIM);
    }
    if (clock) {
        digit(r, 106, 216, seconds % 60u / 10u, 2, GRAY);
        digit(r, 122, 216, seconds % 10u, 2, GRAY);
    } else {
        label(r, 220,
              s->running                    ? "PAUSE"
              : s->timer_ms == OP_TIMER_MAX ? "RESET"
              : s->timer_ms                 ? "RESUME"
                                            : "START",
              GRAY);
    }
    bar(r, 106, 259, 12, 4, clock ? accent : DIM);
    bar(r, 122, 259, 12, 4, clock ? DIM : accent);
}

static bool fail_present(OpState *s) {
    s->dirty = true;
    s->dirty_bands = OP_BAND_FULL;
    s->power_known = false;
    return false;
}

static bool write_range(Row *row, const OpState *s, const OpDisplay *d, int y_start, int y_end) {
    for (row->y = y_start; row->y <= y_end; ++row->y) {
        compose(row, s);
        if (!d->write_row(d->context, (uint16_t)row->y, row->pixels, OP_WIDTH))
            return false;
    }
    return true;
}

bool op_present(OpState *s, const OpDisplay *d) {
    if (!s || !d || !d->power || !d->write_row)
        return false;
    if (!s->dirty)
        return true;
    if (!d->power(d->context, s->awake))
        return fail_present(s);
    if (s->awake) {
        Row row;
        if (!write_range(&row, s, d, 0, OP_HEIGHT - 1))
            return fail_present(s);
    }
    s->dirty = false;
    s->dirty_bands = 0;
    s->power_known = true;
    s->presented_awake = s->awake;
    return true;
}

bool op_present_partial(OpState *s, const OpDisplay *d) {
    if (!s || !d || !d->power || !d->write_row)
        return false;
    if (!s->dirty)
        return true;
    if (!s->power_known || s->presented_awake != s->awake) {
        if (!d->power(d->context, s->awake))
            return fail_present(s);
    }
    if (s->awake) {
        Row row;
        uint8_t bands = s->dirty_bands;
        if ((bands & OP_BAND_FULL) || bands == 0) {
            if (!write_range(&row, s, d, 0, OP_HEIGHT - 1))
                return fail_present(s);
        } else {
            if ((bands & OP_BAND_MAIN) && !write_range(&row, s, d, 94, 170))
                return fail_present(s);
            if ((bands & OP_BAND_BAR) && !write_range(&row, s, d, 187, 200))
                return fail_present(s);
            if ((bands & OP_BAND_FOOTER) && !write_range(&row, s, d, 216, 237))
                return fail_present(s);
        }
    }
    s->dirty = false;
    s->dirty_bands = 0;
    s->power_known = true;
    s->presented_awake = s->awake;
    return true;
}
