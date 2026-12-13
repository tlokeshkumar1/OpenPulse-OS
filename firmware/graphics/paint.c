#include "paint.h"
#include <stdlib.h>
#include <string.h>

const uint16_t palette[J_THEMES] = {CYAN, ORANGE, PURPLE, LIME};
/* Five column pixel alphabet, low bit at top. */
static const uint8_t glyphs[96][5] = {
    ['A' - 32] = {126, 9, 9, 9, 126},   ['B' - 32] = {127, 73, 73, 73, 54},
    ['C' - 32] = {62, 65, 65, 65, 34},  ['D' - 32] = {127, 65, 65, 34, 28},
    ['E' - 32] = {127, 73, 73, 73, 65}, ['F' - 32] = {127, 9, 9, 9, 1},
    ['G' - 32] = {62, 65, 73, 73, 122}, ['H' - 32] = {127, 8, 8, 8, 127},
    ['I' - 32] = {65, 65, 127, 65, 65}, ['J' - 32] = {32, 64, 65, 63, 1},
    ['K' - 32] = {127, 8, 20, 34, 65},  ['L' - 32] = {127, 64, 64, 64, 64},
    ['M' - 32] = {127, 2, 12, 2, 127},  ['N' - 32] = {127, 4, 8, 16, 127},
    ['O' - 32] = {62, 65, 65, 65, 62},  ['P' - 32] = {127, 9, 9, 9, 6},
    ['Q' - 32] = {62, 65, 81, 33, 94},  ['R' - 32] = {127, 9, 25, 41, 70},
    ['S' - 32] = {38, 73, 73, 73, 50},  ['T' - 32] = {1, 1, 127, 1, 1},
    ['U' - 32] = {63, 64, 64, 64, 63},  ['V' - 32] = {31, 32, 64, 32, 31},
    ['W' - 32] = {63, 64, 56, 64, 63},  ['X' - 32] = {99, 20, 8, 20, 99},
    ['Y' - 32] = {7, 8, 112, 8, 7},     ['Z' - 32] = {97, 81, 73, 69, 67},
    ['0' - 32] = {62, 65, 65, 65, 62},  ['1' - 32] = {0, 66, 127, 64, 0},
    ['2' - 32] = {98, 81, 73, 73, 70},  ['3' - 32] = {34, 65, 73, 73, 54},
    ['4' - 32] = {24, 20, 18, 127, 16}, ['5' - 32] = {39, 69, 69, 69, 57},
    ['6' - 32] = {62, 73, 73, 73, 50},  ['7' - 32] = {1, 113, 9, 5, 3},
    ['8' - 32] = {54, 73, 73, 73, 54},  ['9' - 32] = {38, 73, 73, 73, 62},
    [':' - 32] = {0, 0, 54, 0, 0},      ['.' - 32] = {0, 96, 96, 0, 0},
    ['>' - 32] = {0, 65, 34, 20, 8},    ['<' - 32] = {8, 20, 34, 65, 0},
    ['-' - 32] = {8, 8, 8, 8, 8},       ['%' - 32] = {67, 35, 8, 100, 98},
    ['/' - 32] = {64, 48, 8, 6, 1},     ['+' - 32] = {8, 8, 62, 8, 8},
    ['*' - 32] = {20, 8, 62, 8, 20},    ['=' - 32] = {20, 20, 20, 20, 20},
    ['!' - 32] = {0, 0, 95, 0, 0}};
void box(Line *l, int x, int y, int w, int h, int radius, uint16_t c) {
    int t = l->y - y;
    if (t < 0 || t >= h)
        return;
    int inset = 0;
    if (radius > 0) {
        int edge = t < h - 1 - t ? t : h - 1 - t;
        if (edge < radius) {
            int d = radius - edge;
            while (inset < radius &&
                   (radius - inset) * (radius - inset) + d * d > radius * radius)
                inset++;
        }
    }
    int from = x + inset, to = x + w - inset;
    for (int i = from < 0 ? 0 : from; i < to && i < OP_WIDTH; i++)
        l->px[i] = c;
}
void dot(Line *l, int x, int y, int r, uint16_t c) {
    box(l, x - r, y - r, 2 * r + 1, 2 * r + 1, r, c);
}
void text(Line *l, int x, int y, int scale, const char *str, uint16_t c) {
    if (!str || l->y < y || l->y >= y + scale * 7)
        return;
    int xx = x - ((int)strlen(str) * 6 - 1) * scale / 2;
    int bit = (l->y - y) / scale;
    for (; *str; str++, xx += scale * 6) {
        unsigned ch = (unsigned char)*str;
        if (ch < 32 || ch >= 128)
            continue;
        for (int i = 0; i < 5; i++)
            if (glyphs[ch - 32][i] & (1 << bit))
                box(l, xx + i * scale, l->y, scale, 1, 0, c);
    }
}
void stroke(Line *l, int x, int y, int x1, int y1, int width, uint16_t c) {
    if ((l->y < y - width && l->y < y1 - width) || (l->y > y + width && l->y > y1 + width))
        return;
    int count = abs(x - x1) + abs(y - y1);
    if (!count) {
        dot(l, x, y, width, c);
        return;
    }
    for (int i = 0; i <= count; i++)
        dot(l, x + (x1 - x) * i / count, y + (y1 - y) * i / count, width, c);
}
/* Sixty angular steps, with zero at twelve o'clock. */
int dx(int a, int r) {
    static const int sine[] = {0,   105, 208, 309, 407, 500, 588, 669,
                               743, 809, 866, 914, 951, 978, 995, 1000};
    a = (a % 60 + 60) % 60;
    int sign = a >= 30 ? -1 : 1;
    a %= 30;
    return sign * (r * sine[a > 15 ? 30 - a : a] + 500) / 1000;
}
int dy(int a, int r) { return -dx(a + 15, r); }
void orbit(Line *l, int x, int y, int radius, int start, int length, int w, uint16_t c) {
    for (int i = start; i < start + length; i++)
        stroke(l, x + dx(i, radius), y + dy(i, radius), x + dx(i + 1, radius),
               y + dy(i + 1, radius), w, c);
}
bool j_draw(Jarvis *s, const OpDisplay *d) {
    if (!s || !d || !d->write_row || !d->power)
        return false;
    if (!s->dirty)
        return true;
    unsigned fps = j_low(s) ? 2u : J_MAX_FPS;
    if (s->awake && s->frames && s->now - s->last_frame < (1000u + fps - 1) / fps)
        return true;
    if (!d->power(d->context, s->awake))
        goto error;
    if (s->awake) {
        Line l = {.accent = palette[s->prefs.theme]};
        for (l.y = 0; l.y < OP_HEIGHT; l.y++) {
            box(&l, 0, 0, OP_WIDTH, OP_HEIGHT, 0, BG);
            if (s->page == J_HOME)
                face(&l, s);
            else
                screen(&l, s);
            if (s->toast && !s->locked) {
                box(&l, 4, 239, 232, 41, 12, l.accent);
                text(&l, 120, 252, 2, s->toast, BG);
            }
            if (!d->write_row(d->context, (uint16_t)l.y, l.px, OP_WIDTH))
                goto error;
        }
        s->frames++;
    }
    s->dirty = false;
    s->last_frame = s->now;
    return true;
error:
    s->failures++;
    return false;
}
