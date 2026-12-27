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

typedef struct {
    const char *title;
    const char *status;
    const char *hints[3];
    uint16_t accent;
    uint16_t hint_color;
    uint8_t title_x;
    uint8_t status_x;
    uint8_t fraction;
    uint8_t hint_count;
    uint8_t hint_x[3];
    uint8_t sep_x[2];
    uint8_t digits[6];
    bool clock;
} Frame;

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

static inline void span(Row *r, int x, int w, uint16_t color) {
    int i = x < 0 ? 0 : x;
    int end = x + w;
    if (end > OP_WIDTH)
        end = OP_WIDTH;
    for (; i < end; ++i)
        r->pixels[i] = color;
}

static int text_width(const char *text, int scale) {
    int length = 0;
    while (text[length])
        ++length;
    return length ? length * 7 * scale - 2 * scale : 0;
}

static void draw_text(Row *r, int x, int y, const char *text, int shift, uint16_t color) {
    int scale = 1 << shift;
    int height = 7 << shift;
    if (r->y < y || r->y >= y + height)
        return;
    unsigned glyph_row = (unsigned)(r->y - y) >> (unsigned)shift;
    for (; *text; ++text, x += height) {
        if (*text < 'A' || *text > 'Z')
            continue;
        unsigned bits = letters[*text - 'A'][glyph_row];
        for (int i = 0; i < 5; ++i)
            if (bits & (16u >> i))
                span(r, x + (i << shift), scale, color);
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
        draw_text(r, f->title_x, 56, f->title, 1, f->accent);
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
    if (f->clock && y >= 211 && y < 233) {
        digit(r, 106, 211, f->digits[4], 2, GRAY);
        digit(r, 122, 211, f->digits[5], 2, GRAY);
        return true;
    }
    if (!f->clock && y >= 215 && y < 229) {
        draw_text(r, f->status_x, 215, f->status, 1, GRAY);
        return true;
    }
    if (y == 244) {
        span(r, 20, 200, DIM);
        return true;
    }
    if (y >= 252 && y < 259) {
        for (uint8_t i = 0u; i < f->hint_count; ++i) {
            if (i > 0u)
                span(r, f->sep_x[i - 1u], 1, DIM);
            draw_text(r, f->hint_x[i], 252, f->hints[i], 0, f->hint_color);
        }
        return true;
    }
    if (y >= 270 && y < 274) {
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
        const char *status = s->running                    ? "RUNNING"
                             : s->timer_ms == OP_TIMER_MAX ? "LIMIT"
                             : s->timer_ms                 ? "PAUSED"
                                                           : "READY";
        Frame frame = {
            .title = title,
            .status = status,
            .accent = clock ? MINT : AMBER,
            .title_x = (uint8_t)((OP_WIDTH - text_width(title, 2)) / 2),
            .status_x = (uint8_t)(clock ? 0 : (OP_WIDTH - text_width(status, 2)) / 2),
            .fraction = (uint8_t)fraction,
            .digits = {(uint8_t)(left / 10u), (uint8_t)(left % 10u), (uint8_t)(right / 10u),
                       (uint8_t)(right % 10u), (uint8_t)(fraction / 10u),
                       (uint8_t)(fraction % 10u)},
            .clock = clock,
        };
        if (s->wake_hint_ms > 0u) {
            const char *wake = "AWAKE  PRESS AGAIN";
            frame.hints[0] = wake;
            frame.hint_x[0] = (uint8_t)((OP_WIDTH - text_width(wake, 1)) / 2);
            frame.hint_count = 1u;
            frame.hint_color = frame.accent;
        } else {
            uint8_t count = 0u;
            frame.hints[count++] = "NEXT";
            if (!clock) {
                if (s->running) {
                    frame.hints[count++] = "PAUSE";
                } else if (s->timer_ms == OP_TIMER_MAX) {
                    frame.hints[count++] = "RESET";
                } else if (s->timer_ms > 0u) {
                    frame.hints[count++] = "RESUME";
                    frame.hints[count++] = "RESET";
                } else {
                    frame.hints[count++] = "START";
                }
            }
            int widths[3];
            int gap = 20;
            int total = ((int)count - 1) * gap;
            for (uint8_t i = 0u; i < count; ++i) {
                widths[i] = text_width(frame.hints[i], 1);
                total += widths[i];
            }
            int x = (OP_WIDTH - total) / 2;
            for (uint8_t i = 0u; i < count; ++i) {
                if (i > 0u) {
                    frame.sep_x[i - 1u] = (uint8_t)(x + gap / 2);
                    x += gap;
                }
                frame.hint_x[i] = (uint8_t)x;
                x += widths[i];
            }
            frame.hint_count = count;
            frame.hint_color = WHITE;
        }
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
