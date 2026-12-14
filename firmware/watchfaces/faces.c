#include "paint.h"
#include <stdio.h>
#include <string.h>

const char *const labels[] = {"STEP", "BPM", "PWR"};
static void dial(Line *l, int radius, int length, int angle, uint16_t color) {
    stroke(l, 120 + dx(angle, radius), 140 + dy(angle, radius), 120 + dx(angle, length),
           140 + dy(angle, length), 1, color);
}
static void photo(Line *l, const Jarvis *s) {
    if (s->photo) {
        memcpy(l->px, s->photo + l->y * OP_WIDTH, sizeof l->px);
        return;
    }
    /* Procedural twilight mountains when no local photo was supplied. */
    int y = l->y;
    uint16_t sky = (uint16_t)((6 + y / 10) * 2048 + (9 + y / 7) * 32 + 23);
    box(l, 0, 0, 240, 200, 0, sky);
    dot(l, 170, 148, 35, 0xff31);
    for (int x = 0; x < 240; x++) {
        int cliff = 167 + dx(x / 2, 14) + dy(x / 7, 30);
        if (y >= cliff)
            l->px[x] = 0x5970;
        if (y >= 190 + dy(x / 3, 12) + dy(x / 6, 20))
            l->px[x] = 0x2930;
        if (y >= 210 + dx(x / 4, 11))
            l->px[x] = BG;
    }
}
static void ring(Line *l, int r, unsigned value, unsigned goal, uint16_t c) {
    orbit(l, 120, 140, r, 0, 60, 5, EDGE);
    orbit(l, 120, 140, r, 0, (int)(value >= goal ? 60 : value * 60 / goal), 5, c);
}
void face(Line *l, const Jarvis *s) {
    const JPrefs *p = &s->prefs;
    uint16_t a = l->accent;
    unsigned sec = j_seconds(s), h = sec / 3600, m = sec / 60 % 60;
    unsigned hour = p->clock12 ? (h + 11) % 12 + 1 : h;
    int phase = (p->animation && !j_low(s)) ? (int)(s->now / 100 % 60) : 0;
    char time[12], date[16], data[24], charge[16];
    snprintf(time, sizeof time, "%02u:%02u", hour, m);
    snprintf(date, sizeof date, "%02u/%02u", p->day_first ? s->day : s->month,
             p->day_first ? s->month : s->day);
    unsigned value = p->widget == 0   ? s->health.steps
                     : p->widget == 1 ? s->health.heart
                                      : s->battery;
    snprintf(data, sizeof data, "%s %u", labels[p->widget], value);
    snprintf(charge, sizeof charge, "%u%%", s->battery);
    if (p->face == 7)
        photo(l, s);
    if (p->face == 5) {
        for (int i = 0; i < 22; i++)
            for (int j = 0; j < 14; j++) {
                int row = (j * 19 + phase * 4 + i * i * 3) % 270;
                text(l, i * 11 + 5, row, 1, (i + j) % 3 ? "1" : "0", j == 0 ? LIME : 0x02a4);
            }
        box(l, 0, 78, 240, 123, 0, BG);
    }
    switch (p->face) {
    case 0:
        for (int i = 0; i < 60; i++)
            dial(l, 105, i % 5 ? 101 : 96, i, i % 5 ? EDGE : a);
        for (int i = 0; i < 4; i++)
            orbit(l, 120, 140, 93, phase + i * 15, 11, 1, a);
        orbit(l, 120, 140, 81, 1, 58, 0, EDGE);
        orbit(l, 120, 140, 76, 22, 16, 1, a);
        orbit(l, 120, 140, 76, -8, 16, 1, a);
        text(l, 120, 91, 2, "JARVIS", a);
        text(l, 120, 122, 5, time, WHITE);
        text(l, 120, 176, 2, date, a);
        break;
    case 1: {
        text(l, 120, 48, 5, time, WHITE);
        text(l, 120, 99, 2, date, a);
        const unsigned vals[] = {s->health.heart, s->health.oxygen, s->health.steps,
                                 s->health.stress};
        const char *names[] = {"PULSE", "OXYGEN", "STEPS", "STRESS"};
        for (int i = 0; i < 4; i++) {
            int x = 63 + 114 * (i % 2), y = 126 + 57 * (i / 2);
            box(l, x - 54, y, 108, 51, 9, PANEL);
            text(l, x, y + 6, 1, names[i], MUTED);
            char n[16];
            snprintf(n, sizeof n, "%u", vals[i]);
            text(l, x, y + 21, 3, n, i == 0 ? ROSE : a);
        }
        break;
    }
    case 2:
        orbit(l, 120, 140, 104, 0, 60, 1, EDGE);
        for (int i = 0; i < 60; i++)
            dial(l, 98, i % 5 ? 96 : 88, i, i % 5 ? MUTED : a);
        text(l, 120, 83, 1, "OPENPULSE", MUTED);
        text(l, 120, 179, 2, date, MUTED);
        dial(l, 0, 53, (int)(h % 12 * 5 + m / 12), WHITE);
        dial(l, 0, 80, (int)m, WHITE);
        dial(l, -15, 86, (int)(sec % 60), a);
        dot(l, 120, 140, 5, a);
        break;
    case 3: {
        char part[3] = {time[0], time[1], 0};
        text(l, 120, 49, 11, part, WHITE);
        text(l, 120, 140, 11, time + 3, a);
        text(l, 120, 228, 2, date, MUTED);
        break;
    }
    case 4:
        ring(l, 100, s->health.steps, 10000, ROSE);
        ring(l, 85, s->health.duration_raw, 120, LIME);
        ring(l, 70, s->health.standing_raw, 16, a);
        text(l, 120, 126, 4, time, WHITE);
        text(l, 120, 163, 1, date, MUTED);
        break;
    case 5:
        text(l, 120, 105, 6, time, LIME);
        text(l, 120, 168, 2, date, WHITE);
        break;
    case 6:
        box(l, 9, 61, 222, 155, 15, 0xc6ae);
        text(l, 120, 83, 2, "PULSE DIGITAL", BG);
        text(l, 120, 119, 6, time, BG);
        text(l, 120, 183, 2, date, BG);
        for (int i = 0; i < 24; i++)
            box(l, 13 + i * 9, 228, 6, 9, 0, (unsigned)i <= h ? a : EDGE);
        break;
    case 7:
        text(l, 120, 50, 6, time, WHITE);
        text(l, 120, 108, 2, date, WHITE);
        break;
    }
    box(l, 0, 0, 240, 29, 0, BG);
    text(l, 33, 9, 2, "SIM", a);
    text(l, 200, 9, 2, charge, s->battery <= 15 ? ORANGE : WHITE);
    if (p->clock12)
        text(l, 119, 9, 2, h < 12 ? "AM" : "PM", WHITE);
    else if (s->linked)
        text(l, 119, 9, 2, "LINK", a);
    box(l, 0, 250, 240, 34, 0, BG);
    text(l, 120, 258, 2, data, WHITE);
    if (s->notices)
        dot(l, 26, 264, 4, ORANGE);
    if (j_low(s))
        dot(l, 214, 264, 4, LIME);
}
