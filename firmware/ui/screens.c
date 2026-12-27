#include "cards.inc"
#include "paint.h"
#include <stdio.h>
#include <string.h>

static void icon(Line *l, JPage page, int x, int y, uint16_t c) {
    if (l->y < y - 23 || l->y > y + 23)
        return;
    dot(l, x, y, 22, c);
    dot(l, x, y - 3, 19, c);
    switch (page) {
    case J_AI:
    case J_FACES_PAGE:
    case J_NAV:
    case J_FIND:
        orbit(l, x, y, 13, 0, 60, 1, BG);
        orbit(l, x, y, 7, 0, 60, 1, BG);
        dot(l, x, y, 3, BG);
        break;
    case J_SETTINGS:
    case J_THEMES_PAGE:
    case J_DESIGN:
        for (int i = -1; i <= 1; i++) {
            stroke(l, x - 10, y + 7 * i, x + 10, y + 7 * i, 1, BG);
            dot(l, x + (i ? 4 : -4), y + 7 * i, 3, BG);
        }
        break;
    case J_REPLY:
    case J_NOTES:
    case J_CALENDAR:
        box(l, x - 12, y - 10, 25, 19, 4, BG);
        if (page == J_REPLY)
            stroke(l, x - 7, y + 6, x - 9, y + 12, 2, BG);
        box(l, x - 8, y - 5, 16, 2, 0, c);
        box(l, x - 8, y + 1, 11, 2, 0, c);
        break;
    case J_CALC:
    case J_GAME:
        for (int i = 0; i < 4; i++)
            box(l, x - 11 + (i % 2) * 13, y - 11 + (i / 2) * 13, 10, 10, 2, BG);
        break;
    case J_WALLET:
    case J_PC:
        box(l, x - 14, y - 10, 28, 20, 3, BG);
        box(l, x - 11, y - 5, 22, 3, 0, c);
        break;
    case J_ALARM:
    case J_TIMER:
    case J_STOPWATCH:
        orbit(l, x, y, 12, 0, 60, 1, BG);
        stroke(l, x, y, x, y - 9, 1, BG);
        stroke(l, x, y, x + 6, y + 4, 1, BG);
        break;
    case J_ENERGY:
    case J_DIAG:
    case J_WORKOUT:
        for (int i = 0; i < 4; i++)
            box(l, x - 11 + i * 6, y + 4 - i * 5, 4, 7 + i * 5, 1, BG);
        break;
    default: {
        char glyph[2] = {j_names[page][0], 0};
        text(l, x, y - 10, 3, glyph, BG);
    }
    }
}
static void launcher(Line *l, const Jarvis *s) {
    static const uint16_t colors[] = {CYAN,  PURPLE, MUTED, LIME,  ORANGE,
                                      WHITE, ROSE,   CYAN,  PURPLE};
    for (unsigned i = 0; i < 9; i++) {
        JPage app = (JPage)(J_AI + s->launcher * 9 + i);
        if (app >= J_COUNT)
            break;
        int x = 40 + 80 * (int)(i % 3), y = 68 + 70 * (int)(i / 3);
        uint16_t c = app == J_SOS ? ROSE : colors[i];
        icon(l, app, x, y, c);
        text(l, x, y + 27, 1, j_names[app], WHITE);
    }
    for (unsigned i = 0; i < (J_COUNT - J_AI + 8u) / 9u; i++)
        dot(l, 99 + 14 * (int)i, 267, 3, i == s->launcher ? l->accent : EDGE);
}
void screen(Line *l, const Jarvis *s) {
    box(l, 0, 0, 240, 40, 0, PANEL);
    text(l, 20, 12, 2, "<", l->accent);
    text(l, 115, 12, 2, j_names[s->page], WHITE);
    text(l, 215, 15, 1, "SIM", l->accent);
    if (s->page == J_LAUNCHER) {
        launcher(l, s);
        return;
    }
    if (s->page == J_WALLET) {
        box(l, 21, 44, 198, 198, 0, WHITE);
        if (l->y >= 68 && l->y < 218) {
            for (int x = 0; x < 25; x++)
                if (qr[s->wallet][(l->y - 68) / 6][x])
                    box(l, 45 + 6 * x, l->y, 6, 1, 0, 0);
        }
        text(l, 120, 256, 2, s->wallet ? "TICKET DEMO" : "UPI DEMO ONLY", l->accent);
        return;
    }
    if (s->page == J_GAME || s->page == J_CALC) {
        char header[24];
        if (s->page == J_CALC)
            snprintf(header, sizeof header, "%c %u", s->app.operation ? s->app.operation : ' ',
                     s->app.value);
        else
            snprintf(header, sizeof header, "HITS %u", s->app.score);
        text(l, 120, 56, 3, header, WHITE);
        if (s->page == J_GAME) {
            for (unsigned i = 0; i < 9; i++) {
                int x = 40 + (int)(i % 3) * 80, y = 124 + (int)(i / 3) * 64;
                dot(l, x, y, 23, EDGE);
                if (s->app.target == i) {
                    dot(l, x, y, 18, l->accent);
                    dot(l, x, y, 8, BG);
                }
            }
        } else {
            for (int i = 0; i < 16; i++) {
                int x = (i % 4) * 60, y = 92 + (i / 4) * 48;
                char label[] = {"789/456*123-0C=+"[i], 0};
                box(l, x + 2, y + 2, 56, 44, 10, PANEL);
                text(l, x + 30, y + 14, 3, label, i % 4 == 3 || i >= 13 ? l->accent : WHITE);
            }
        }
        return;
    }
    if (l->y < 44 || l->y >= 274)
        return;
    unsigned row = (unsigned)(l->y - 44) / 46;
    char buffer[32];
    const char *label = j_option(s, row, buffer);
    if (!label)
        return;
    int y = 44 + (int)row * 46;
    bool hot = (s->page == J_PRIVACY && row == 1) ||
               (s->page == J_CONTROL && row == 0 && s->linked) ||
               (s->page == J_REPLY && s->choice == row) ||
               (s->page == J_THEMES_PAGE && row == s->prefs.theme) ||
               (s->page == J_RULES && row == s->prefs.automation);
    uint16_t c = s->page == J_SOS ? ROSE : l->accent;
    box(l, 7, y + 2, 226, 42, 11, hot ? c : PANEL);
    text(l, 120, y + 16, strlen(label) > 18 ? 1 : 2, label, hot ? BG : row == 3 ? c : WHITE);
}
