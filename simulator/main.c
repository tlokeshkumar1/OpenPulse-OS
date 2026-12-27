#define _POSIX_C_SOURCE 200809L
/* SDL is confined to this host adapter. No physical device or network handles. */
#include "jarvis.h"
#include <SDL.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

typedef struct {
    SDL_Window *window;
    SDL_Renderer *renderer;
    SDL_Texture *texture;
    uint16_t pixels[OP_HEIGHT][OP_WIDTH];
    bool on, pressed;
    int x, y;
} Desktop;

static bool write_row(void *context, uint16_t y, const uint16_t *pixels, uint16_t n) {
    Desktop *d = context;
    if (y >= OP_HEIGHT || n != OP_WIDTH)
        return false;
    memcpy(d->pixels[y], pixels, OP_WIDTH * sizeof *pixels);
    return true;
}
static bool power(void *context, bool on) {
    Desktop *d = context;
    d->on = on;
    return true;
}
static bool present(Desktop *d, const Jarvis *s) {
    Uint8 gain = (Uint8)(j_low(s) ? 110 : 75 + 45 * s->prefs.brightness);
    if (SDL_SetTextureColorMod(d->texture, gain, gain, gain) < 0 ||
        SDL_UpdateTexture(d->texture, NULL, d->pixels, OP_WIDTH * 2) < 0 ||
        SDL_RenderClear(d->renderer) < 0)
        return false;
    if (d->on && SDL_RenderCopy(d->renderer, d->texture, NULL, NULL) < 0)
        return false;
    SDL_RenderPresent(d->renderer);
    return true;
}
static bool send_event(Jarvis *s, JKind kind, int x, int y) {
    return j_post(s, (JEvent){kind, x, y});
}
static void pointer(Desktop *d, Jarvis *s, bool down, int x, int y) {
    if (down) {
        d->pressed = true;
        d->x = x;
        d->y = y;
        return;
    }
    if (!d->pressed)
        return;
    d->pressed = false;
    int dx = x - d->x, dy = y - d->y;
    JKind kind = J_TAP;
    if (abs(dx) > 24 || abs(dy) > 24)
        kind = abs(dx) > abs(dy) ? (dx > 0 ? J_RIGHT : J_LEFT) : (dy > 0 ? J_DOWN : J_UP);
    send_event(s, kind, x, y);
}
static void key(Jarvis *s, SDL_Keycode k) {
    if (k == SDLK_ESCAPE) {
        send_event(s, J_BACK, 0, 0);
        return;
    }
    if ((s->page == J_NOTES || s->page == J_CALC) && k >= 8 && k < 127) {
        send_event(s, J_CHAR, k, 0);
        return;
    }
    switch (k) {
    case SDLK_UP:
        send_event(s, J_UP, 0, 0);
        break;
    case SDLK_DOWN:
        send_event(s, J_DOWN, 0, 0);
        break;
    case SDLK_LEFT:
        send_event(s, J_LEFT, 0, 0);
        break;
    case SDLK_RIGHT:
        send_event(s, J_RIGHT, 0, 0);
        break;
    case SDLK_SPACE:
    case SDLK_RETURN:
        send_event(s, J_BUTTON, 0, 0);
        break;
    case SDLK_b:
        send_event(s, J_LINK, 0, 0);
        break;
    case SDLK_n:
        send_event(s, J_MESSAGE, 0, 0);
        break;
    case SDLK_c:
        send_event(s, J_INCOMING, 0, 0);
        break;
    case SDLK_s:
        send_event(s, J_SLEEP, 0, 0);
        break;
    case SDLK_r:
        send_event(s, J_RAISE, 0, 0);
        break;
    case SDLK_MINUS:
        send_event(s, J_BATTERY, s->battery > 10 ? (int)s->battery - 10 : 0, 0);
        break;
    case SDLK_EQUALS:
        send_event(s, J_BATTERY, s->battery < 90 ? (int)s->battery + 10 : 100, 0);
        break;
    default:
        break;
    }
}
static bool load(const char *path, JPrefs *p) {
    FILE *f = fopen(path, "rb");
    if (!f)
        return false;
    uint8_t bytes[J_RECORD];
    bool ok = fread(bytes, 1, sizeof bytes, f) == sizeof bytes && fgetc(f) == EOF &&
              j_decode(p, bytes);
    fclose(f);
    return ok;
}
static bool save(const char *path, const JPrefs *p) {
    char tmp[1024];
    int n = snprintf(tmp, sizeof tmp, "%s.XXXXXX", path);
    if (n < 0 || n >= (int)sizeof tmp)
        return false;
    int fd = mkstemp(tmp);
    if (fd < 0)
        return false;
    FILE *f = fdopen(fd, "wb");
    if (!f) {
        close(fd);
        remove(tmp);
        return false;
    }
    uint8_t bytes[J_RECORD];
    j_encode(p, bytes);
    bool ok =
        fwrite(bytes, 1, sizeof bytes, f) == sizeof bytes && fflush(f) == 0 && fsync(fd) == 0;
    if (fclose(f) != 0)
        ok = false;
    if (!ok || rename(tmp, path) != 0) {
        remove(tmp);
        return false;
    }
    return true;
}
static SDL_Surface *photo(const char *path) {
    SDL_Surface *img = SDL_LoadBMP(path);
    if (!img)
        return NULL;
    SDL_Surface *out = NULL;
    if (img->w == OP_WIDTH && img->h == OP_HEIGHT)
        out = SDL_ConvertSurfaceFormat(img, SDL_PIXELFORMAT_RGB565, 0);
    SDL_FreeSurface(img);
    return out;
}
static bool snapshot(Desktop *d, const char *dir, unsigned index) {
    char path[1024];
    int n = snprintf(path, sizeof path, "%s/%02u.bmp", dir, index);
    if (n < 0 || n >= (int)sizeof path)
        return false;
    SDL_Surface *img = SDL_CreateRGBSurfaceWithFormatFrom(d->pixels, OP_WIDTH, OP_HEIGHT, 16,
                                                          OP_WIDTH * 2, SDL_PIXELFORMAT_RGB565);
    if (!img)
        return false;
    FILE *file = fopen(path, "wbx");
    SDL_RWops *io = file ? SDL_RWFromFP(file, SDL_TRUE) : NULL;
    if (file && !io)
        fclose(file);
    bool ok = io && SDL_SaveBMP_RW(img, io, 1) == 0;
    SDL_FreeSurface(img);
    return ok;
}
static bool settings_smoke(const JPrefs *defaults) {
    char dir[] = "/tmp/op-settings-XXXXXX";
    if (!mkdtemp(dir))
        return false;
    char path[128], orphan[128];
    snprintf(path, sizeof path, "%s/prefs", dir);
    snprintf(orphan, sizeof orphan, "%s/prefs.interrupted", dir);
    JPrefs next = *defaults, loaded = *defaults;
    next.face = 7;
    bool ok = save(path, defaults);
    FILE *f = fopen(orphan, "wbx");
    if (f) {
        fputs("partial", f);
        fclose(f);
    } else
        ok = false;
    ok = ok && load(path, &loaded) && loaded.face == defaults->face && save(path, &next) &&
         load(path, &loaded) && loaded.face == 7;
    if (truncate(path, 5) != 0 || load(path, &loaded) || loaded.face != 7)
        ok = false;
    remove(orphan);
    remove(path);
    rmdir(dir);
    return ok;
}
static bool smoke(Desktop *d, Jarvis *s, OpDisplay *display, const char *dir) {
    if (!settings_smoke(&s->prefs))
        return false;
    s->prefs.installed = 1;
    for (unsigned i = 0; i < J_FACES + J_COUNT - 1; i++) {
        s->prefs.face = (uint8_t)(i % J_FACES);
        s->locked = false;
        JPage expected = i < J_FACES ? J_HOME : (JPage)(i - J_FACES + 1);
        j_open(s, expected);
        if (s->page != expected)
            return false;
        j_run(s, s->previous + 125);
        if (!j_draw(s, display) || s->dirty || !present(d, s) || (dir && !snapshot(d, dir, i)))
            return false;
    }
    s->locked = false;
    j_open(s, J_HOME);
    pointer(d, s, true, 120, 10);
    pointer(d, s, false, 120, 190);
    j_run(s, s->previous + 100);
    if (s->page != J_CONTROL)
        return false;
    key(s, SDLK_b);
    key(s, SDLK_n);
    key(s, SDLK_SPACE);
    j_run(s, s->previous + 100);
    if (!s->linked || s->notices != 1 || s->page != J_HOME)
        return false;
    pointer(d, s, true, 100, 100);
    pointer(d, s, false, 100, 100);
    j_run(s, s->previous + 100);
    if (s->page != J_LAUNCHER)
        return false;
    printf("SDL smoke passed: %u frames, %zu state bytes, %s video\n", s->frames, sizeof *s,
           SDL_GetCurrentVideoDriver());
    return true;
}
int main(int argc, char **argv) {
    const char *dir = NULL, *image = NULL;
    bool test = false;
    for (int i = 1; i < argc; i++) {
        if (!strcmp(argv[i], "--smoke"))
            test = true;
        else if (!strcmp(argv[i], "--frames") && i + 1 < argc) {
            dir = argv[++i];
            test = true;
        } else if (!strcmp(argv[i], "--photo") && i + 1 < argc)
            image = argv[++i];
        else {
            fprintf(stderr,
                    "jarvis [--smoke | --frames empty-directory] [--photo 240x284.bmp]\n");
            return 2;
        }
    }
    if (SDL_Init(SDL_INIT_VIDEO | SDL_INIT_TIMER) < 0) {
        fprintf(stderr, "%s\n", SDL_GetError());
        return 1;
    }
    static Desktop d;
    OpDisplay display = {&d, write_row, power};
    d.window = SDL_CreateWindow("OpenPulse OS   /   JARVIS   /   SIMULATED",
                                SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED, 480, 568,
                                test ? SDL_WINDOW_HIDDEN : SDL_WINDOW_RESIZABLE);
    if (d.window)
        d.renderer = SDL_CreateRenderer(d.window, -1, SDL_RENDERER_SOFTWARE);
    if (d.renderer)
        d.texture = SDL_CreateTexture(d.renderer, SDL_PIXELFORMAT_RGB565,
                                      SDL_TEXTUREACCESS_STREAMING, OP_WIDTH, OP_HEIGHT);
    if (!d.texture || SDL_RenderSetLogicalSize(d.renderer, OP_WIDTH, OP_HEIGHT) < 0) {
        fprintf(stderr, "%s\n", SDL_GetError());
        SDL_Quit();
        return 1;
    }
    Jarvis s;
    if (test)
        j_init(&s, 0, 2026, 12, 13, 36582);
    else {
        time_t stamp = time(NULL);
        struct tm *t = localtime(&stamp);
        if (!t || !j_init(&s, SDL_GetTicks(), (unsigned)t->tm_year + 1900,
                          (unsigned)t->tm_mon + 1, (unsigned)t->tm_mday,
                          (unsigned)(t->tm_hour * 3600 + t->tm_min * 60 + t->tm_sec)))
            return 1;
    }
    SDL_Surface *img = image ? photo(image) : NULL;
    if (image && !img) {
        fprintf(stderr, "Expected 240 x 284 BMP\n");
        return 1;
    }
    if (img)
        s.photo = img->pixels;
    bool ok = true;
    if (test)
        ok = smoke(&d, &s, &display, dir);
    else {
        char *root = SDL_GetPrefPath("OpenPulse", "JarvisSim");
        char path[960] = {0};
        if (root) {
            int n = snprintf(path, sizeof path, "%sprefs.v1", root);
            SDL_free(root);
            if (n < 0 || n >= (int)sizeof path)
                path[0] = 0;
        }
        if (*path)
            load(path, &s.prefs);
        bool running = true;
        while (running) {
            SDL_Event e;
            bool expose = false;
            while (SDL_PollEvent(&e)) {
                if (e.type == SDL_QUIT)
                    running = false;
                if (e.type == SDL_WINDOWEVENT)
                    expose = true;
                if (e.type == SDL_KEYDOWN && !e.key.repeat)
                    key(&s, e.key.keysym.sym);
                if (e.type == SDL_MOUSEBUTTONDOWN || e.type == SDL_MOUSEBUTTONUP)
                    pointer(&d, &s, e.type == SDL_MOUSEBUTTONDOWN, e.button.x, e.button.y);
            }
            j_run(&s, SDL_GetTicks());
            if (s.save) {
                if (!*path || !save(path, &s.prefs)) {
                    s.failures++;
                    j_toast(&s, "SAVE FAILED");
                }
                s.save = false;
            }
            bool pending = s.dirty;
            if (!j_draw(&s, &display) ||
                ((expose || (pending && !s.dirty)) && !present(&d, &s))) {
                ok = false;
                break;
            }
            SDL_Delay(s.awake ? 10u : 60u);
        }
    }
    if (!ok)
        fprintf(stderr, "Simulator failed: %s\n", SDL_GetError());
    SDL_FreeSurface(img);
    SDL_DestroyTexture(d.texture);
    SDL_DestroyRenderer(d.renderer);
    SDL_DestroyWindow(d.window);
    SDL_Quit();
    return ok ? 0 : 1;
}
