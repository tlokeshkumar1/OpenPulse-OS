#include "pulse.h"

enum {
    INK = 0x0842,
    WHITE = 0xf7df,
    MINT = 0x3fd6,
    DIM = 0x4350,
    GRAY = 0x9d38,
    AMBER = 0xfd67
};
typedef struct {
    uint16_t pixels[OP_WIDTH];
    int y;
} Row;

/* A compact, fixed set of 5x7 glyphs (A-Z). Rows are packed MSB-left. */
static const uint8_t letters[26][7] = {
    ['A' - 'A'] = {14, 17, 17, 31, 17, 17, 17}, ['B' - 'A'] = {30, 17, 17, 30, 17, 17, 30},
    ['C' - 'A'] = {15, 16, 16, 16, 16, 16, 15}, ['D' - 'A'] = {30, 17, 17, 17, 17, 17, 30},
    ['E' - 'A'] = {31, 16, 16, 30, 16, 16, 31}, ['F' - 'A'] = {31, 16, 16, 30, 16, 16, 16},
    ['G' - 'A'] = {14, 17, 16, 23, 17, 17, 14}, ['H' - 'A'] = {17, 17, 17, 31, 17, 17, 17},
    ['I' - 'A'] = {14, 4, 4, 4, 4, 4, 14},      ['J' - 'A'] = {7, 2, 2, 2, 18, 18, 12},
    ['K' - 'A'] = {17, 18, 20, 24, 20, 18, 17}, ['L' - 'A'] = {16, 16, 16, 16, 16, 16, 31},
    ['M' - 'A'] = {17, 27, 21, 21, 17, 17, 17}, ['N' - 'A'] = {17, 25, 25, 21, 19, 19, 17},
    ['O' - 'A'] = {14, 17, 17, 17, 17, 17, 14}, ['P' - 'A'] = {30, 17, 17, 30, 16, 16, 16},
    ['Q' - 'A'] = {14, 17, 17, 17, 21, 18, 13}, ['R' - 'A'] = {30, 17, 17, 30, 20, 18, 17},
    ['S' - 'A'] = {15, 16, 16, 14, 1, 1, 30},   ['T' - 'A'] = {31, 4, 4, 4, 4, 4, 4},
    ['U' - 'A'] = {17, 17, 17, 17, 17, 17, 14}, ['V' - 'A'] = {17, 17, 17, 17, 17, 10, 4},
    ['W' - 'A'] = {17, 17, 17, 21, 21, 21, 10}, ['X' - 'A'] = {17, 17, 10, 4, 10, 17, 17},
    ['Y' - 'A'] = {17, 17, 10, 4, 4, 4, 4},     ['Z' - 'A'] = {31, 1, 2, 4, 8, 16, 31}};

static void bar(Row *r, int x, int y, int w, int h, uint16_t color) {
    if (r->y < y || r->y >= y + h)
        return;
    for (int i = x < 0 ? 0 : x; i < x + w && i < OP_WIDTH; ++i)
        r->pixels[i] = color;
}

static int text_width(const char *text, int scale) {
    int length = 0;
    while (text[length])
        ++length;
    return length ? length * 7 * scale - 2 * scale : 0;
}

static void draw_text(Row *r, int x, int y, const char *text, int scale, uint16_t color) {
    int height = 7 * scale;
    if (r->y < y || r->y >= y + height)
        return;
    for (; *text; ++text, x += 7 * scale) {
        if (*text < 'A' || *text > 'Z')
            continue;
        unsigned bits = letters[*text - 'A'][(r->y - y) / scale];
        for (int i = 0; i < 5; ++i)
            if (bits & (16u >> i))
                bar(r, x + scale * i, y, scale, height, color);
    }
}

static void label(Row *r, int y, const char *text, uint16_t color) {
    draw_text(r, (OP_WIDTH - text_width(text, 2)) / 2, y, text, 2, color);
}

static void action_bar(Row *r, const OpState *s, uint16_t accent) {
    bar(r, 20, 244, 200, 1, DIM);
    if (s->wake_hint_ms > 0u) {
        const char *wake = "AWAKE  PRESS AGAIN";
        draw_text(r, (OP_WIDTH - text_width(wake, 1)) / 2, 252, wake, 1, accent);
        return;
    }
    const char *hints[3];
    int count = 0;
    hints[count++] = "NEXT";
    if (s->page == OP_TIMER) {
        if (s->running) {
            hints[count++] = "PAUSE";
        } else if (s->timer_ms == OP_TIMER_MAX) {
            hints[count++] = "RESET";
        } else if (s->timer_ms > 0u) {
            hints[count++] = "RESUME";
            hints[count++] = "RESET";
        } else {
            hints[count++] = "START";
        }
    }
    int gap = 20;
    int total = (count - 1) * gap;
    for (int i = 0; i < count; ++i)
        total += text_width(hints[i], 1);
    int x = (OP_WIDTH - total) / 2;
    for (int i = 0; i < count; ++i) {
        if (i > 0) {
            bar(r, x + gap / 2, 252, 1, 7, DIM);
            x += gap;
        }
        draw_text(r, x, 252, hints[i], 1, WHITE);
        x += text_width(hints[i], 1);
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
        digit(r, 106, 211, seconds % 60u / 10u, 2, GRAY);
        digit(r, 122, 211, seconds % 10u, 2, GRAY);
    } else {
        label(r, 215,
              s->running                    ? "RUNNING"
              : s->timer_ms == OP_TIMER_MAX ? "LIMIT"
              : s->timer_ms                 ? "PAUSED"
                                            : "READY",
              GRAY);
    }
    action_bar(r, s, accent);
    bar(r, 106, 270, 12, 4, clock ? accent : DIM);
    bar(r, 122, 270, 12, 4, clock ? DIM : accent);
}

bool op_present(OpState *s, const OpDisplay *d) {
    if (!s || !d || !d->power || !d->write_row)
        return false;
    if (!s->dirty)
        return true;
    if (!d->power(d->context, s->awake))
        return false;
    if (s->awake) {
        Row row;
        for (row.y = 0; row.y < OP_HEIGHT; ++row.y) {
            compose(&row, s);
            if (!d->write_row(d->context, (uint16_t)row.y, row.pixels, OP_WIDTH))
                return false;
        }
    }
    s->dirty = false;
    return true;
}
