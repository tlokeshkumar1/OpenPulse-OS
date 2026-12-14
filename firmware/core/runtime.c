#include "jarvis.h"
#include <string.h>

static unsigned days(unsigned year, unsigned month) {
    static const unsigned lengths[] = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};
    return lengths[month - 1] +
           (unsigned)(month == 2 && year % 4 == 0 && (year % 100 != 0 || year % 400 == 0));
}
bool j_init(Jarvis *s, uint32_t tick, unsigned y, unsigned m, unsigned d, unsigned seconds) {
    if (!s || y < 1970 || y > 9999 || !m || m > 12 || !d || d > days(y, m) || seconds >= 86400)
        return false;
    *s = (Jarvis){.previous = tick,
                  .year = y,
                  .month = m,
                  .day = d,
                  .origin = seconds * 1000u,
                  .battery = 86,
                  .awake = true,
                  .dirty = true,
                  .prefs = {.animation = 1, .brightness = 4, .haptic = 1, .raise = 1}};
    j_sample(s);
    return true;
}
bool j_low(const Jarvis *s) { return s->prefs.saver || s->battery <= 15; }
unsigned j_seconds(const Jarvis *s) {
    return (unsigned)((s->origin + s->now) / 1000u % 86400u);
}
bool j_post(Jarvis *s, JEvent e) {
    if ((unsigned)e.kind > J_CHAR ||
        (e.kind == J_TAP && (e.x < 0 || e.x >= OP_WIDTH || e.y < 0 || e.y >= OP_HEIGHT)))
        return false;
    if (s->queued == J_QUEUE) {
        s->dropped++;
        return false;
    }
    s->queue[(s->head + s->queued++) % J_QUEUE] = e;
    return true;
}
void j_open(Jarvis *s, JPage page) {
    if ((unsigned)page >= J_COUNT || (s->locked && page != J_LOCK))
        return;
    if (page == J_CUSTOM && !s->prefs.installed) {
        j_toast(s, "INSTALL FIRST");
        return;
    }
    if (s->page >= J_AI)
        s->stops++;
    if (page >= J_AI)
        s->starts++;
    s->return_page = page == J_PRIVACY && s->page >= J_AI ? s->page : J_LAUNCHER;
    s->page = page;
    s->choice = 0;
    s->confirm_until = 0;
    s->toast = NULL;
    s->app = (JLocal){0};
    s->dirty = true;
    if (page == J_LOCK)
        s->locked = true;
}
void j_toast(Jarvis *s, const char *msg) {
    s->toast = msg;
    s->toast_until = s->now + 2000;
    s->dirty = true;
}
void j_notify(Jarvis *s, JNotice id) {
    if ((unsigned)id >= N_COUNT)
        return;
    if (s->notices < J_INBOX)
        s->notices++;
    memmove(s->inbox + 1, s->inbox, (s->notices - 1) * sizeof(JNotice));
    s->inbox[0] = id;
    s->dirty = true;
    if (!s->prefs.dnd) {
        if (s->battery && s->prefs.haptic)
            s->vibrations++;
        if (s->battery && !s->locked) {
            s->awake = true;
            s->last_input = s->now;
            j_toast(s, j_notices[id]);
        }
    }
}
static void battery(Jarvis *s, unsigned value) {
    bool warn = s->battery > 15 && value <= 15;
    s->battery = value;
    s->dirty = true;
    if (warn)
        j_notify(s, N_LOW);
    if (!value) {
        s->awake = false;
        s->linked = false;
        s->reply_until = 0;
        s->confirm_until = 0;
        s->calling = false;
    }
}
static void event(Jarvis *s, JEvent e) {
    if (e.kind == J_BATTERY) {
        if (e.x >= 0 && e.x <= 100)
            battery(s, (unsigned)e.x);
        return;
    }
    if (!s->battery)
        return;
    if (e.kind == J_LINK) {
        s->linked = !s->linked;
        s->reply_until = 0;
        if (s->page >= J_AI)
            s->choice = 0;
        s->confirm_until = 0;
        if (!s->linked)
            s->calling = false;
        j_toast(s, s->linked ? "SIM LINK ON" : "SIM LINK OFF");
        return;
    }
    if (e.kind == J_MESSAGE || e.kind == J_INCOMING) {
        if (!s->linked) {
            j_toast(s, "PHONE OFFLINE");
            return;
        }
        if (e.kind == J_INCOMING)
            s->calling = true;
        if (e.kind == J_MESSAGE)
            s->reply_until = s->now + 60000;
        j_notify(s, e.kind == J_MESSAGE ? N_MESSAGE : N_CALL);
        return;
    }
    if (e.kind == J_SLEEP) {
        s->awake = false;
        s->dirty = true;
        s->confirm_until = 0;
        return;
    }
    if (e.kind == J_RAISE && !s->prefs.raise)
        return;
    s->last_input = s->now;
    s->dirty = true;
    s->toast = NULL;
    if (!s->awake) {
        s->awake = true;
        return;
    }
    if (s->locked) {
        if (e.kind == J_UP) {
            s->locked = false;
            j_open(s, J_HOME);
        }
        return;
    }
    if (e.kind == J_BUTTON) {
        static const JPage targets[] = {J_LAUNCHER, J_CONTROL, J_AI, J_LOCK};
        j_open(s, s->page == J_HOME ? targets[s->prefs.button] : J_HOME);
    } else if (e.kind == J_BACK)
        j_open(s, J_HOME);
    else if (e.kind == J_CHAR)
        j_key(s, e.x);
    else if (e.kind == J_TAP)
        j_tap(s, e.x, e.y);
    else if (e.kind == J_RAISE)
        return;
    else if (s->page == J_HOME) {
        if (e.kind == J_DOWN)
            j_open(s, J_CONTROL);
        if (e.kind == J_UP)
            j_open(s, J_INBOX_PAGE);
        if (e.kind == J_LEFT)
            j_open(s, J_WIDGETS);
        if (e.kind == J_RIGHT)
            j_open(s, J_HEALTH);
    } else if (s->page == J_LAUNCHER && (e.kind == J_LEFT || e.kind == J_RIGHT)) {
        unsigned pages = (J_COUNT - J_AI + 8u) / 9u;
        s->launcher = (s->launcher + (e.kind == J_LEFT ? 1u : pages - 1u)) % pages;
    } else if (s->page == J_PRIVACY && (e.kind == J_LEFT || e.kind == J_RIGHT)) {
        s->permission = (s->permission + (e.kind == J_LEFT ? 1u : P_COUNT - 1u)) % P_COUNT;
    } else if (s->page == J_HEALTH && (e.kind == J_LEFT || e.kind == J_RIGHT))
        s->choice ^= 1;
    else
        j_open(s, J_HOME);
}
static void due(Jarvis *s, uint64_t *deadline, JNotice notice) {
    if (*deadline && s->now >= *deadline) {
        *deadline = 0;
        j_notify(s, notice);
    }
}
void j_run(Jarvis *s, uint32_t tick) {
    uint32_t delta = tick - s->previous;
    s->previous = tick;
    uint64_t before = s->now;
    s->now += delta;
    uint64_t midnights = (s->origin + s->now) / 86400000u - (s->origin + before) / 86400000u;
    while (midnights--) {
        if (++s->day > days(s->year, s->month)) {
            s->day = 1;
            if (++s->month > 12) {
                s->month = 1;
                s->year++;
            }
        }
    }
    uint64_t idle = (j_low(s) ? 8u : J_IDLE_SECONDS) * 1000u;
    uint64_t deadline = s->last_input + idle;
    uint64_t active =
        s->awake && deadline > before ? (deadline < s->now ? deadline : s->now) - before : 0;
    s->active_ms += active;
    s->sleep_ms += delta - active;
    if (s->battery) {
        s->drain_ms +=
            active * (j_low(s) ? 1u : s->prefs.brightness) + ((delta - active) / 10u);
        unsigned loss = (unsigned)(s->drain_ms / 300000u);
        s->drain_ms %= 300000u;
        if (loss) {
            if (loss > s->battery)
                loss = s->battery;
            s->used += loss;
            battery(s, s->battery - loss);
        }
    }
    if (s->awake && s->now >= deadline)
        event(s, (JEvent){.kind = J_SLEEP});
    if (s->toast && s->now >= s->toast_until) {
        s->toast = NULL;
        s->dirty = true;
    }
    if (s->confirm_until && s->now >= s->confirm_until) {
        s->confirm_until = 0;
        s->dirty = true;
    }
    if (s->battery && s->now - s->last_sample >= J_BACKGROUND_MS * (j_low(s) ? 4u : 1u)) {
        j_sample(s);
        s->last_sample = s->now;
        s->dirty = true;
    }
    if (s->prefs.automation == 1) {
        unsigned hour = j_seconds(s) / 3600;
        s->prefs.dnd = hour >= 22 || hour < 7;
    }
    due(s, &s->timer, N_TIMER);
    due(s, &s->alarm, N_ALARM);
    due(s, &s->reminder, N_REMINDER);
    while (s->queued) {
        JEvent e = s->queue[s->head];
        s->head = (s->head + 1) % J_QUEUE;
        s->queued--;
        event(s, e);
        if (e.kind == J_LINK && s->linked && s->prefs.automation == 2 && !s->locked && s->awake)
            j_open(s, J_WIDGETS);
    }
    if (s->awake) {
        bool animate = s->prefs.animation && !j_low(s) &&
                       (s->page == J_HOME || s->page == J_BREATHE || s->page == J_STOPWATCH);
        if (s->now - s->last_frame >=
            (animate ? (1000u + J_ANIMATION_FPS - 1) / J_ANIMATION_FPS : 1000u))
            s->dirty = true;
    }
}
