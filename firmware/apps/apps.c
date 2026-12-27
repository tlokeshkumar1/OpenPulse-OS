#include "jarvis.h"
#include <stdio.h>
#include <string.h>
const char *const j_names[J_COUNT] = {
    "HOME",     "APPS",    "CONTROLS", "NOTICES", "WIDGETS", "HEALTH",  "LOCKED",
    "JARVIS",   "FACES",   "SETTINGS", "REPLY",   "CALC",    "NOTES",   "AGENDA",
    "TAP GAME", "WALLET",  "ROUTE",    "PC",      "LIGHTS",  "DEV",     "INSTALL",
    "RULES",    "BATTERY", "SOS",      "PRIVACY", "THEMES",  "DESIGN",  "STOPWATCH",
    "TIMER",    "ALARM",   "BREATHE",  "WORKOUT", "MUSIC",   "WEATHER", "CAMERA",
    "FIND",     "CALL",    "STEP TILE"};
const char *const j_faces[J_FACES] = {"JARVIS", "ULTRA",  "CLASSIC", "MINIMAL",
                                      "RINGS",  "MATRIX", "RETRO",   "PHOTO"};
static const char *const themes[] = {"ION", "EMBER", "ORCHID", "LIME"};
static const char *const widgets[] = {"STEPS", "PULSE", "BATTERY"};
static const char *const actions[] = {"APPS", "CONTROLS", "JARVIS", "LOCK"};
static const char *const rules[] = {"OFF", "DND 22 - 07", "LINK - WIDGETS"};
static const char *const replies[] = {"ON MY WAY", "THANK YOU", "BUSY NOW"};
static const char *const digits = "789/456*123-0C=+";

bool j_install(Jarvis *s, unsigned bytes, unsigned slots, JPermission cap) {
    if (bytes > J_APP_BYTES || slots != 1 || s->prefs.installed || cap != P_STEPS ||
        bytes < sizeof(unsigned)) {
        j_toast(s, "MANIFEST DENIED");
        return false;
    }
    s->prefs.installed = 1;
    s->prefs.grant[P_STEPS] = 0;
    s->save = true;
    j_toast(s, "TILE INSTALLED");
    return true;
}
static void calculator(Jarvis *s, char key) {
    JLocal *a = &s->app;
    if (key == 'C') {
        *a = (JLocal){0};
        return;
    }
    if (key >= '0' && key <= '9') {
        if (a->fresh)
            a->value = 0;
        a->fresh = false;
        if (a->value < 10000000u)
            a->value = a->value * 10u + (unsigned)(key - '0');
        return;
    }
    if (key == '=') {
        uint64_t lhs = a->operand, rhs = a->value, result;
        if (!a->operation)
            return;
        if ((a->operation == '/' && !rhs) || (a->operation == '-' && lhs < rhs)) {
            j_toast(s, "UNSIGNED ERROR");
            return;
        }
        switch (a->operation) {
        case '+':
            result = lhs + rhs;
            break;
        case '-':
            result = lhs - rhs;
            break;
        case '*':
            result = lhs * rhs;
            break;
        default:
            result = lhs / rhs;
        }
        if (result > 99999999u) {
            j_toast(s, "OVERFLOW");
            return;
        }
        a->value = (unsigned)result;
        a->operation = 0;
    } else if (key && strchr("+-*/", key)) {
        a->operand = a->value;
        a->operation = key;
    }
    a->fresh = true;
}
void j_key(Jarvis *s, int key) {
    if (key < 0 || key > 127)
        return;
    if (s->page == J_CALC) {
        calculator(s, (char)key);
        return;
    }
    if (s->page != J_NOTES)
        return;
    size_t len = strlen(s->prefs.note);
    if (key == 8 && len)
        s->prefs.note[len - 1] = 0;
    else if (key >= 32 && key <= 126 && len < 20) {
        s->prefs.note[len] = (char)(key >= 'a' && key <= 'z' ? key - 32 : key);
        s->prefs.note[len + 1] = 0;
    }
    s->save = true;
}
static void toggle(uint64_t now, bool *running, uint64_t *start, uint64_t *elapsed) {
    if (*running)
        *elapsed += now - *start;
    else
        *start = now;
    *running = !*running;
}
static void phone(Jarvis *s, JPermission p, unsigned row) {
    if (row == 4) {
        s->permission = p;
        j_open(s, J_PRIVACY);
    } else if (row == 3)
        j_request(s, p);
}
void j_tap(Jarvis *s, int x, int y) {
    if (x < 0 || x >= OP_WIDTH || y < 0 || y >= OP_HEIGHT || !s->awake || s->locked)
        return;
    JPrefs *p = &s->prefs;
    JPrefs previous = *p;
    if (s->page == J_HOME) {
        j_open(s, J_LAUNCHER);
        return;
    }
    if (y < 44) {
        j_open(s, J_HOME);
        return;
    }
    unsigned i = (unsigned)(y - 44) / 46u;
    if (s->page == J_LAUNCHER) {
        if (y < 254)
            j_open(s, (JPage)(J_AI + s->launcher * 9u + (unsigned)(y - 44) / 70u * 3u +
                              (unsigned)x / 80u));
        else
            s->launcher = (s->launcher + 1) % ((J_COUNT - J_AI + 8u) / 9u);
        return;
    }
    if (s->page == J_CALC) {
        if (y >= 92)
            calculator(s, digits[(y - 92) / 48 * 4 + x / 60]);
        return;
    }
    if (s->page == J_GAME) {
        if (y >= 92 && (unsigned)((y - 92) / 64 * 3 + x / 80) == s->app.target) {
            s->app.score++;
            s->app.target = (s->app.target + 1u + (s->app.score * 7u) % 8u) % 9;
        }
        return;
    }
    if (i >= 5)
        return;
    switch (s->page) {
    case J_CONTROL:
        if (i == 0)
            j_post(s, (JEvent){.kind = J_LINK});
        if (i == 1) {
            p->dnd ^= 1;
            if (p->automation == 1)
                p->automation = 0;
        }
        if (i == 2)
            p->brightness = p->brightness % 4 + 1;
        if (i == 3)
            p->saver ^= 1;
        if (i == 4)
            j_open(s, J_LOCK);
        break;
    case J_INBOX_PAGE:
        if (i < s->notices) {
            JNotice n = s->inbox[i];
            memmove(s->inbox + i, s->inbox + i + 1, (--s->notices - i) * sizeof(JNotice));
            if (n == N_MESSAGE)
                j_open(s, J_REPLY);
            if (n == N_CALL)
                j_open(s, J_CALL);
        }
        break;
    case J_HEALTH:
        s->choice ^= 1;
        break;
    case J_WIDGETS: {
        static const JPage links[] = {J_HEALTH, J_WEATHER, J_CALENDAR, J_MEDIA, J_ENERGY};
        j_open(s, links[i]);
        break;
    }
    case J_FACES_PAGE:
        if (i == 0 || i == 1)
            p->face = (uint8_t)((p->face + (i ? 1 : 7)) % J_FACES);
        if (i == 2)
            j_open(s, J_DESIGN);
        if (i == 3)
            p->animation ^= 1;
        if (i == 4)
            j_open(s, J_HOME);
        break;
    case J_DESIGN:
        if (i == 0)
            p->widget = (uint8_t)((p->widget + 1) % 3);
        if (i == 1)
            p->theme = (uint8_t)((p->theme + 1) % J_THEMES);
        if (i == 2)
            p->clock12 ^= 1;
        if (i == 3)
            p->day_first ^= 1;
        if (i == 4)
            j_open(s, J_HOME);
        break;
    case J_SETTINGS:
        if (i == 0)
            p->button = (uint8_t)((p->button + 1) % 4);
        if (i == 1)
            p->haptic ^= 1;
        if (i == 2)
            p->raise ^= 1;
        if (i == 3)
            j_open(s, J_PRIVACY);
        if (i == 4)
            j_open(s, J_CONTROL);
        break;
    case J_PRIVACY:
        if (i == 0 || i == 2)
            s->permission = (s->permission + (i ? 1u : P_COUNT - 1u)) % P_COUNT;
        if (i == 1)
            p->grant[s->permission] ^= 1;
        if (i == 3)
            memset(p->grant, 0, sizeof p->grant);
        if (i == 4)
            j_open(s, s->return_page);
        break;
    case J_THEMES_PAGE:
        if (i < 4)
            p->theme = (uint8_t)i;
        else
            j_open(s, J_HOME);
        break;
    case J_INSTALL:
        if (i == 3) {
            if (p->installed) {
                p->installed = 0;
                p->grant[P_STEPS] = 0;
            } else
                j_install(s, 64, 1, P_STEPS);
        }
        if (i == 4)
            j_open(s, J_CUSTOM);
        break;
    case J_RULES:
        if (i < 3) {
            p->automation = (uint8_t)i;
            p->dnd = 0;
        }
        break;
    case J_NOTES:
        if (i == 2) {
            if (x < 80)
                s->choice = (s->choice + 26) % 27;
            else if (x >= 160)
                s->choice = (s->choice + 1) % 27;
            else
                j_key(s, s->choice == 26 ? ' ' : 'A' + (int)s->choice);
        }
        if (i == 3)
            j_key(s, 8);
        if (i == 4)
            memset(p->note, 0, sizeof p->note);
        break;
    case J_AI:
        if (i == 1) {
            s->app.value = (s->app.value + 1) % 3;
            s->choice = 0;
        }
        phone(s, P_AI, i);
        break;
    case J_REPLY:
        if (i < 3)
            s->choice = i;
        else
            phone(s, P_REPLY, i);
        break;
    case J_CALENDAR:
        if (i == 2)
            s->reminder = s->reminder ? 0 : s->now + 60000;
        else
            phone(s, P_CALENDAR, i);
        break;
    case J_NAV:
        phone(s, P_LOCATION, i);
        break;
    case J_PC:
        phone(s, P_PC, i);
        break;
    case J_HOMEKIT:
        phone(s, P_HOME, i);
        break;
    case J_SOS:
        phone(s, P_SOS, i);
        break;
    case J_MEDIA:
        phone(s, P_MEDIA, i);
        break;
    case J_WEATHER:
        phone(s, P_WEATHER, i);
        break;
    case J_CAMERA:
        phone(s, P_CAMERA, i);
        break;
    case J_FIND:
        phone(s, P_FIND, i);
        break;
    case J_CALL:
        phone(s, P_CALL, i);
        break;
    case J_CUSTOM:
        phone(s, P_STEPS, i);
        break;
    case J_WALLET:
        s->wallet ^= 1;
        break;
    case J_TIMER:
        if (i == 1)
            s->timer = s->now + 10000;
        if (i == 2)
            s->timer = s->now + 60000;
        if (i == 3)
            s->timer = 0;
        break;
    case J_ALARM:
        if (i == 0)
            s->choice = (s->choice + 1) % 24;
        if (i == 1)
            s->app.value = (s->app.value + 5) % 60;
        if (i == 2) {
            unsigned wait =
                (86400u + s->choice * 3600u + s->app.value * 60u - j_seconds(s)) % 86400u;
            s->alarm = s->now + (wait ? wait : 86400u) * 1000u;
        }
        if (i == 3)
            s->alarm = 0;
        break;
    case J_STOPWATCH:
        if (i == 2)
            toggle(s->now, &s->watch_running, &s->watch_started, &s->watch_elapsed);
        if (i == 3 && !s->watch_running)
            s->watch_elapsed = 0;
        break;
    case J_WORKOUT:
        if (i == 2)
            toggle(s->now, &s->work_running, &s->work_started, &s->work_elapsed);
        if (i == 3 && !s->work_running)
            s->work_elapsed = 0;
        break;
    default:
        break;
    }
    if (memcmp(&previous, p, sizeof previous))
        s->save = true;
}
static const char *on(unsigned value) { return value ? "ON" : "OFF"; }
#define FORMAT(...)                                                                            \
    do {                                                                                       \
        snprintf(buffer, 32, __VA_ARGS__);                                                     \
        return buffer;                                                                         \
    } while (0)
#define ROWS(...) return ((const char *[]){__VA_ARGS__, NULL, NULL, NULL, NULL, NULL})[i]
const char *j_option(const Jarvis *s, unsigned i, char buffer[32]) {
    if (i >= 5)
        return NULL;
    const JPrefs *p = &s->prefs;
    const JHealth *h = &s->health;
    switch (s->page) {
    case J_CONTROL:
        if (i == 2)
            FORMAT("BRIGHTNESS   %u/4", p->brightness);
        ROWS(s->linked ? "PHONE   LINKED" : "PHONE   OFFLINE",
             p->dnd ? "DND   ON" : "DND   OFF", "", p->saver ? "SAVER   ON" : "SAVER   OFF",
             "LOCK SCREEN");
    case J_LOCK:
        ROWS(NULL, "SCREEN LOCKED", "SWIPE UP TO OPEN");
    case J_WIDGETS:
        ROWS("ACTIVITY", "WEATHER", "AGENDA", "MUSIC", "BATTERY");
    case J_INBOX_PAGE:
        return i < s->notices ? j_notices[s->inbox[i]] : (!i ? "NO NOTICES" : NULL);
    case J_HEALTH:
        if (s->choice) {
            if (i == 0)
                FORMAT("DIST RAW   %u", h->distance_raw);
            if (i == 1)
                FORMAT("CAL RAW    %u", h->calories_raw);
            if (i == 2)
                FORMAT("STAND RAW  %u", h->standing_raw);
            if (i == 3)
                FORMAT("ACTIVE RAW %u", h->duration_raw);
            return "PREVIOUS";
        }
        if (i == 0)
            FORMAT("STEPS     %u", h->steps);
        if (i == 1)
            FORMAT("PULSE     %u", h->heart);
        if (i == 2)
            FORMAT("OXYGEN    %u", h->oxygen);
        if (i == 3)
            FORMAT("STRESS    %u", h->stress);
        FORMAT("SLEEP %uH %uM  >", h->sleep_minutes / 60, h->sleep_minutes % 60);
    case J_FACES_PAGE:
        if (i == 0)
            FORMAT("< %s", j_faces[p->face]);
        ROWS("", "NEXT FACE  >", "DESIGN", p->animation ? "MOTION ON" : "MOTION OFF",
             "VIEW FACE");
    case J_DESIGN:
        if (i == 0)
            FORMAT("DATA  %s", widgets[p->widget]);
        if (i == 1)
            FORMAT("TONE  %s", themes[p->theme]);
        ROWS("", "", p->clock12 ? "12 HOUR" : "24 HOUR", p->day_first ? "DD/MM" : "MM/DD",
             "VIEW FACE");
    case J_SETTINGS:
        if (i == 0)
            FORMAT("KEY  %s", actions[p->button]);
        if (i == 1)
            FORMAT("HAPTIC  %s", on(p->haptic));
        if (i == 2)
            FORMAT("RAISE  %s", on(p->raise));
        ROWS("", "", "", "PRIVACY", "CONTROLS");
    case J_THEMES_PAGE:
        if (i < 4)
            FORMAT("%s %s", i == p->theme ? ">" : " ", themes[i]);
        return "HOME";
    case J_PRIVACY:
        if (i == 1)
            FORMAT("ACCESS  %s", on(p->grant[s->permission]));
        if (i == 0)
            FORMAT("< %s", j_permissions[s->permission]);
        ROWS("", "", "NEXT  >", "REVOKE ALL", "RETURN");
    case J_RULES:
        if (i < 3)
            FORMAT("%s %s", i == p->automation ? ">" : " ", rules[i]);
        return NULL;
    case J_DIAG:
        if (i == 0)
            FORMAT("STATE %u B", (unsigned)sizeof *s);
        if (i == 1)
            FORMAT("FRAMES %u", s->frames);
        if (i == 2)
            FORMAT("DROPPED %u", s->dropped);
        if (i == 3)
            FORMAT("DENIED %u", s->denied);
        FORMAT("FAULTS %u", s->failures);
    case J_ENERGY:
        if (i == 0)
            FORMAT("CHARGE  %u%%", s->battery);
        if (i == 1)
            FORMAT("USED    %u%%", s->used);
        if (i == 2)
            FORMAT("AWAKE %u S", (unsigned)(s->active_ms / 1000));
        if (i == 3)
            FORMAT("SLEEP %u S", (unsigned)(s->sleep_ms / 1000));
        return j_low(s) ? "LOW POWER" : "NORMAL POWER";
    case J_INSTALL:
        ROWS("STEP TILE", "64 B / ONE SLOT", "NEEDS STEPS",
             p->installed ? "UNINSTALL" : "INSTALL", "OPEN TILE");
    case J_NOTES:
        if (i == 0)
            FORMAT("%.10s", p->note);
        if (i == 1)
            FORMAT("%.10s", strlen(p->note) > 10 ? p->note + 10 : "");
        if (i == 2)
            FORMAT("<    %c    >", s->choice == 26 ? ' ' : 'A' + (int)s->choice);
        ROWS("", "", "", "BACKSPACE", "CLEAR NOTE");
    case J_TIMER:
        if (i == 0)
            FORMAT("%u SEC", s->timer ? (unsigned)((s->timer - s->now + 999) / 1000) : 0);
        ROWS("", "START 10 SEC", "START 1 MIN", "CANCEL");
    case J_ALARM:
        if (i == 0)
            FORMAT("HOUR   %02u", s->choice);
        if (i == 1)
            FORMAT("MINUTE %02u", s->app.value);
        if (i == 4 && s->alarm)
            FORMAT("IN %u MIN", (unsigned)((s->alarm - s->now + 59999) / 60000));
        ROWS("", "", "SET ALARM", "CANCEL");
    case J_STOPWATCH:
    case J_WORKOUT: {
        bool watch = s->page == J_STOPWATCH;
        bool running = watch ? s->watch_running : s->work_running;
        uint64_t elapsed =
            (watch ? s->watch_elapsed : s->work_elapsed) +
            (running ? s->now - (watch ? s->watch_started : s->work_started) : 0);
        if (i == 0)
            FORMAT("%02u:%02u.%u", (unsigned)(elapsed / 60000), (unsigned)(elapsed / 1000 % 60),
                   (unsigned)(elapsed / 100 % 10));
        ROWS("", watch ? "ELAPSED" : "WALK", running ? "PAUSE" : "START",
             running ? NULL : "RESET");
    }
    case J_BREATHE:
        ROWS(NULL, s->now / 4000 % 2 ? "EXHALE" : "INHALE", "4 SEC CYCLE");
    default:
        break;
    }
    if (i == 4)
        return "PERMISSION";
    switch (s->page) {
    case J_AI: {
        static const char *const prompts[] = {"STATUS QUERY >", "WEATHER >", "NEXT EVENT >"};
        static const char *const answers[] = {"SIM - ALL CLEAR", "SIM - SUNNY",
                                              "SIM - MEETING"};
        ROWS("PHONE ASSISTANT", prompts[s->app.value], s->choice ? answers[s->app.value] : NULL,
             "ASK JARVIS");
    }
    case J_CALENDAR:
        ROWS("TODAY", s->choice ? "TEAM MEETING" : "SYNC TO VIEW",
             s->reminder ? "CANCEL REMINDER" : "REMIND IN 1 MIN", "SYNC CALENDAR");
    case J_REPLY:
        if (i < 3)
            FORMAT("%s %s", i == s->choice ? ">" : " ", replies[i]);
        return "SEND DEMO";
    case J_NAV: {
        static const char *const turns[] = {"ROUTE PREVIEW", "TURN RIGHT", "TURN LEFT",
                                            "ARRIVED"};
        static const char *const distances[] = {NULL, "120 M", "45 M", "0 M"};
        ROWS("PHONE GPS", turns[s->choice], distances[s->choice], "GET DIRECTIONS");
    }
    case J_PC:
        ROWS("PC MEDIA", s->playing ? "PLAYING" : "PAUSED", NULL, "PLAY / PAUSE");
    case J_HOMEKIT:
        ROWS("DESK LAMP", s->lamp ? "ON" : "OFF", NULL, "TOGGLE LIGHT");
    case J_SOS:
        ROWS("DEMO ONLY", "NO REAL CALL", NULL, s->confirm_until ? "CONFIRM DEMO" : "SOS DEMO");
    case J_MEDIA:
        if (i == 1)
            FORMAT("TRACK %u", s->track + 1);
        ROWS("PHONE MUSIC", NULL, NULL, "NEXT TRACK");
    case J_WEATHER:
        ROWS("FORECAST", s->choice ? "SUN 24 C" : NULL, NULL, "REFRESH");
    case J_CAMERA:
        if (i == 1)
            FORMAT("SHOTS %u", s->shots);
        ROWS("PHONE CAMERA", NULL, NULL, "TAKE DEMO SHOT");
    case J_FIND:
        ROWS("FIND PHONE", NULL, NULL, "RING PHONE");
    case J_CALL:
        ROWS(s->calling ? "SAM CALLING" : "NO CALL", NULL, NULL, "REJECT CALL");
    case J_CUSTOM:
        if (i == 1 && s->choice && p->grant[P_STEPS])
            FORMAT("%u STEPS", h->steps);
        ROWS("STEP TILE", NULL, NULL, "READ STEPS");
    default:
        return NULL;
    }
}
