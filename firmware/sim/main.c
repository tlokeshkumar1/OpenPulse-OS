#include "pulse.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* Host-only PPM sink. The portable core never owns a framebuffer. */
static bool row(void *ctx, uint16_t y, const uint16_t *pixels, uint16_t width) {
    FILE *file = ctx;
    if (y >= OP_HEIGHT || width != OP_WIDTH)
        return false;
    for (unsigned i = 0; i < width; ++i) {
        unsigned p = pixels[i];
        unsigned char rgb[3] = {(unsigned char)((p >> 11) * 255 / 31),
                                (unsigned char)(((p >> 5) & 63) * 255 / 63),
                                (unsigned char)((p & 31) * 255 / 31)};
        if (fwrite(rgb, 1, sizeof rgb, file) != sizeof rgb)
            return false;
    }
    return true;
}

static bool power(void *ctx, bool on) {
    return on && fprintf(ctx, "P6\n%d %d\n255\n", OP_WIDTH, OP_HEIGHT) > 0;
}

int main(int argc, char **argv) {
    if (argc != 3 || (strcmp(argv[1], "clock") && strcmp(argv[1], "timer"))) {
        fprintf(stderr, "usage: %s clock|timer new-output.ppm\n", argv[0]);
        return EXIT_FAILURE;
    }
    OpState s;
    if (!op_init(&s, 0, 10 * 3600 + 9 * 60 + 42))
        return EXIT_FAILURE;
    if (!strcmp(argv[1], "timer")) {
        op_step(&s, OP_NEXT, 0);
        op_step(&s, OP_SELECT, 0);
        op_step(&s, OP_TICK, 83000);
        op_step(&s, OP_SELECT, 83500); /* wake only */
    }
    FILE *out = fopen(argv[2], "wbx");
    if (!out) {
        perror("create new PPM");
        return EXIT_FAILURE;
    }
    OpDisplay display = {out, row, power};
    bool ok = op_present(&s, &display);
    if (fclose(out) != 0 || !ok)
        return EXIT_FAILURE;
    return EXIT_SUCCESS;
}
