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

typedef struct {
    const char *title;
    const char *action;
    uint16_t accent;
    uint8_t title_x;
    uint8_t action_x;
    uint8_t fraction;
    uint8_t digits[6];
    bool clock;
} Frame;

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

static inline void span(Row *r, int x, int w, uint16_t color) {
    int i = x < 0 ? 0 : x;
    int end = x + w;
    if (end > OP_WIDTH)
        end = OP_WIDTH;
    for (; i < end; ++i)
        r->pixels[i] = color;
}

static uint8_t label_x(const char *text) {
    int length = 0;
    while (text[length])
        ++length;
    return (uint8_t)((OP_WIDTH - length * 14 + 4) / 2);
}

static void label(Row *r, int x, int y, const char *text, uint16_t color) {
    if (r->y < y || r->y >= y + 14)
        return;
    unsigned glyph_row = (unsigned)(r->y - y) >> 1;
    for (; *text; ++text, x += 14) {
        if (*text < 'A' || *text > 'Z')
            continue;
        unsigned bits = letters[*text - 'A'][glyph_row];
        for (int i = 0; i < 5; ++i)
            if (bits & (16u >> i))
                span(r, x + 2 * i, 2, color);
    }
}

/* Seven segments ordered clockwise from the top, then the middle. */
static void digit(Row *r, int x, int y, unsigned n, int u, uint16_t color) {
    static const uint8_t mask[10] = {63, 6, 91, 79, 102, 109, 125, 7, 127, 111};
    static const uint8_t rects[7][4] = {{1, 0, 4, 1}, {5, 1, 1, 4}, {5, 6, 1, 4}, {1, 10, 4, 1},
                                        {0, 6, 1, 4}, {0, 1, 1, 4}, {1, 5, 4, 1}};
    int dy = r->y - y;
    if (dy < 0 || dy >= 11 * u)
        return;
    uint8_t m = mask[n];
    for (int i = 0; i < 7; ++i) {
        if (!(m & (1u << i)))
            continue;
        const uint8_t *b = rects[i];
        int sy = b[1] * u;
        if (dy >= sy && dy < sy + b[3] * u)
            span(r, x + b[0] * u, b[2] * u, color);
    }
}

static bool compose(Row *r, const Frame *f) {
    int y = r->y;
    if (y >= 17 && y < 45) {
        static const uint8_t heights[5] = {6, 16, 28, 14, 8};
        for (int i = 0; i < 5; ++i) {
            int top = 31 - heights[i] / 2;
            if (y >= top && y < top + heights[i])
                span(r, 102 + 8 * i, 5, f->accent);
        }
        return true;
    }
    if (y >= 56 && y < 70) {
        label(r, f->title_x, 56, f->title, f->accent);
        return true;
    }
    if (y >= 94 && y < 171) {
        digit(r, 23, 94, f->digits[0], 7, WHITE);
        digit(r, 73, 94, f->digits[1], 7, WHITE);
        if ((y >= 114 && y < 121) || (y >= 144 && y < 151))
            span(r, 117, 6, f->accent);
        digit(r, 126, 94, f->digits[2], 7, f->accent);
        digit(r, 176, 94, f->digits[3], 7, f->accent);
        return true;
    }
    if (y >= 187 && y < 201) {
        unsigned step = y < 193 ? 5u : 1u;
        for (unsigned i = 0; i < 60u; i += step)
            span(r, 31 + 3 * (int)i, 2, i <= f->fraction ? f->accent : DIM);
        return true;
    }
    if (f->clock && y >= 216 && y < 238) {
        digit(r, 106, 216, f->digits[4], 2, GRAY);
        digit(r, 122, 216, f->digits[5], 2, GRAY);
        return true;
    }
    if (!f->clock && y >= 220 && y < 234) {
        label(r, f->action_x, 220, f->action, GRAY);
        return true;
    }
    if (y >= 259 && y < 263) {
        span(r, 106, 12, f->clock ? f->accent : DIM);
        span(r, 122, 12, f->clock ? DIM : f->accent);
        return true;
    }
    return false;
}

bool op_present(OpState *s, const OpDisplay *d) {
    if (!s || !d || !d->power || !d->write_row)
        return false;
    if (!s->dirty)
        return true;
    if (!d->power(d->context, s->awake))
        return false;
    if (s->awake) {
        bool clock = s->page == OP_CLOCK;
        unsigned seconds = (clock ? s->wall_ms : s->timer_ms) / 1000u;
        unsigned left = clock ? seconds / 3600u : seconds / 60u;
        unsigned right = clock ? seconds / 60u % 60u : seconds % 60u;
        unsigned fraction = clock ? seconds % 60u : s->timer_ms % 1000u * 60u / 1000u;
        const char *title = clock ? "OPENPULSE" : "STOPWATCH";
        const char *action = s->running                    ? "PAUSE"
                             : s->timer_ms == OP_TIMER_MAX ? "RESET"
                             : s->timer_ms                 ? "RESUME"
                                                           : "START";
        Frame frame = {
            .title = title,
            .action = action,
            .accent = clock ? MINT : AMBER,
            .title_x = label_x(title),
            .action_x = clock ? 0u : label_x(action),
            .fraction = (uint8_t)fraction,
            .digits = {(uint8_t)(left / 10u), (uint8_t)(left % 10u), (uint8_t)(right / 10u),
                       (uint8_t)(right % 10u), (uint8_t)(fraction / 10u),
                       (uint8_t)(fraction % 10u)},
            .clock = clock,
        };
        Row row;
        span(&row, 0, OP_WIDTH, INK);
        bool clean = true;
        for (row.y = 0; row.y < OP_HEIGHT; ++row.y) {
            if (!clean) {
                span(&row, 0, OP_WIDTH, INK);
                clean = true;
            }
            clean = !compose(&row, &frame);
            if (!d->write_row(d->context, (uint16_t)row.y, row.pixels, OP_WIDTH))
                return false;
        }
    }
    s->dirty = false;
    return true;
}
