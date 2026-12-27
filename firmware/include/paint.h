#ifndef PAINT_H
#define PAINT_H
#include "jarvis.h"
typedef struct {
    uint16_t px[OP_WIDTH];
    int y;
    uint16_t accent;
} Line;
enum {
    BG = 0x0022,
    PANEL = 0x08a4,
    EDGE = 0x11a7,
    WHITE = 0xf7ff,
    MUTED = 0x8d16,
    CYAN = 0x1eff,
    ORANGE = 0xfd45,
    ROSE = 0xfacf,
    LIME = 0x9fe4,
    PURPLE = 0xbc7f
};
void box(Line *, int x, int y, int w, int h, int radius, uint16_t c);
void dot(Line *, int x, int y, int r, uint16_t c);
void text(Line *, int x, int y, int scale, const char *, uint16_t c);
void stroke(Line *, int x, int y, int x1, int y1, int width, uint16_t c);
void orbit(Line *, int x, int y, int radius, int start, int length, int width, uint16_t c);
int dx(int angle, int radius);
int dy(int angle, int radius);
void face(Line *, const Jarvis *);
void screen(Line *, const Jarvis *);
extern const uint16_t palette[J_THEMES];
#endif
