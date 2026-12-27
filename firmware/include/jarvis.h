#ifndef JARVIS_H
#define JARVIS_H
#include "pulse.h"
#include <stddef.h>

#ifndef J_MEMORY_BYTES
#define J_MEMORY_BYTES 4096
#endif
#ifndef J_MAX_FPS
#define J_MAX_FPS 20
#endif
#ifndef J_ANIMATION_FPS
#define J_ANIMATION_FPS 10
#endif
#ifndef J_IDLE_SECONDS
#define J_IDLE_SECONDS 30
#endif
#ifndef J_APP_BYTES
#define J_APP_BYTES 256
#endif
#ifndef J_BACKGROUND_MS
#define J_BACKGROUND_MS 5000
#endif
#define J_QUEUE 16
#define J_FACES 8
#define J_THEMES 4
#define J_INBOX 5
#define J_RECORD 64
typedef enum {
    J_HOME,
    J_LAUNCHER,
    J_CONTROL,
    J_INBOX_PAGE,
    J_WIDGETS,
    J_HEALTH,
    J_LOCK,
    J_AI,
    J_FACES_PAGE,
    J_SETTINGS,
    J_REPLY,
    J_CALC,
    J_NOTES,
    J_CALENDAR,
    J_GAME,
    J_WALLET,
    J_NAV,
    J_PC,
    J_HOMEKIT,
    J_DIAG,
    J_INSTALL,
    J_RULES,
    J_ENERGY,
    J_SOS,
    J_PRIVACY,
    J_THEMES_PAGE,
    J_DESIGN,
    J_STOPWATCH,
    J_TIMER,
    J_ALARM,
    J_BREATHE,
    J_WORKOUT,
    J_MEDIA,
    J_WEATHER,
    J_CAMERA,
    J_FIND,
    J_CALL,
    J_CUSTOM,
    J_COUNT
} JPage;
typedef enum {
    J_TAP,
    J_UP,
    J_DOWN,
    J_LEFT,
    J_RIGHT,
    J_BUTTON,
    J_BACK,
    J_SLEEP,
    J_RAISE,
    J_LINK,
    J_BATTERY,
    J_MESSAGE,
    J_INCOMING,
    J_CHAR
} JKind;
typedef struct {
    JKind kind;
    int x, y;
} JEvent;
typedef enum {
    P_AI,
    P_REPLY,
    P_CALENDAR,
    P_LOCATION,
    P_PC,
    P_HOME,
    P_SOS,
    P_MEDIA,
    P_WEATHER,
    P_CAMERA,
    P_FIND,
    P_CALL,
    P_STEPS,
    P_COUNT
} JPermission;
typedef enum { N_MESSAGE, N_CALL, N_TIMER, N_ALARM, N_REMINDER, N_LOW, N_COUNT } JNotice;
typedef struct {
    uint8_t face, theme, widget, clock12, day_first, animation, brightness, haptic, raise, dnd,
        saver, button, installed, automation;
    uint8_t grant[P_COUNT];
    char note[21];
} JPrefs;
typedef struct {
    unsigned steps, heart, oxygen, stress, sleep_minutes, distance_raw, calories_raw,
        standing_raw, duration_raw;
} JHealth;
typedef struct {
    uint32_t value, operand, score;
    char operation;
    bool fresh;
    unsigned target;
} JLocal;
typedef struct {
    JPrefs prefs;
    const uint16_t *photo; /* Optional borrowed 240 x 284 RGB565 image. */
    JHealth health;
    JLocal app;
    JPage page, return_page;
    JEvent queue[J_QUEUE];
    unsigned head, queued, dropped, starts, stops, requests, denied, vibrations, frames,
        failures;
    JNotice inbox[J_INBOX];
    unsigned notices;
    uint64_t now, origin, last_input, last_frame, last_sample, alarm, timer, reminder,
        confirm_until, toast_until;
    uint64_t watch_started, watch_elapsed, work_started, work_elapsed, active_ms, sleep_ms,
        drain_ms;
    uint32_t previous;
    unsigned year, month, day, battery, used, launcher, permission, choice, wallet;
    /* One synthetic phone session, never persisted. */
    uint64_t reply_until;
    unsigned last_reply, track, shots;
    bool lamp, playing;
    bool awake, locked, dirty, save, linked, watch_running, work_running, calling;
    const char *toast;
} Jarvis;
_Static_assert(sizeof(JLocal) <= J_APP_BYTES, "increase J_APP_BYTES");
_Static_assert(sizeof(Jarvis) <= J_MEMORY_BYTES, "state exceeds J_MEMORY_BYTES");
_Static_assert(J_MAX_FPS > 0 && J_MAX_FPS <= 60 && J_ANIMATION_FPS > 0 &&
                   J_ANIMATION_FPS <= J_MAX_FPS,
               "FPS limits");
_Static_assert(J_BACKGROUND_MS > 0 && J_IDLE_SECONDS > 0, "scheduler configuration");

bool j_init(Jarvis *, uint32_t tick, unsigned year, unsigned month, unsigned day,
            unsigned seconds);
bool j_post(Jarvis *, JEvent);
void j_run(Jarvis *, uint32_t tick);
bool j_draw(Jarvis *, const OpDisplay *);
bool j_low(const Jarvis *);
unsigned j_seconds(const Jarvis *);
void j_open(Jarvis *, JPage);
void j_notify(Jarvis *, JNotice);
void j_toast(Jarvis *, const char *);
void j_tap(Jarvis *, int x, int y);
bool j_install(Jarvis *, unsigned bytes, unsigned slots, JPermission cap);
void j_key(Jarvis *, int key);
void j_sample(Jarvis *);
bool j_request(Jarvis *, JPermission);
void j_encode(const JPrefs *, uint8_t out[J_RECORD]);
bool j_decode(JPrefs *, const uint8_t in[J_RECORD]);
extern const char *const j_names[J_COUNT],
    *const j_faces[J_FACES], *const j_permissions[P_COUNT], *const j_notices[N_COUNT];
const char *j_option(const Jarvis *, unsigned index, char buffer[32]);
#endif
