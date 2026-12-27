#include "jarvis.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static Jarvis s;
static void reset(void) { assert(j_init(&s, 0, 2026, 12, 13, 36582)); }
static void advance(uint32_t ms) { j_run(&s, s.previous + ms); }
static void emit(JKind k, int x, int y) {
    assert(j_post(&s, (JEvent){k, x, y}));
    advance(0);
}
static void event(JKind k) { emit(k, 0, 0); }
static void tap(int i) { emit(J_TAP, 120, 65 + 46 * i); }
static void timekeeping(void) {
    assert(!j_init(&s, 0, 2100, 2, 29, 0));
    assert(j_init(&s, UINT32_MAX - 300, 2024, 2, 28, 86399));
    advance(1000);
    assert(s.day == 29 && s.month == 2 && j_seconds(&s) == 0);
    advance(86400000);
    assert(s.day == 1 && s.month == 3);
    reset();
    j_open(&s, J_TIMER);
    tap(1);
    advance(9999);
    assert(!s.notices);
    advance(1);
    assert(s.inbox[0] == N_TIMER && !s.timer);
    j_open(&s, J_ALARM);
    tap(0);
    tap(1);
    tap(2);
    assert(s.alarm > s.now);
    advance((uint32_t)(s.alarm - s.now));
    assert(!s.alarm && s.inbox[0] == N_ALARM);
}
static void input(void) {
    reset();
    JPage destinations[] = {J_INBOX_PAGE, J_CONTROL, J_WIDGETS, J_HEALTH};
    for (unsigned i = 0; i < 4; i++) {
        event((JKind)(J_UP + i));
        assert(s.page == destinations[i]);
        event(J_BACK);
    }
    assert(!j_post(&s, (JEvent){J_TAP, 240, 0}));
    assert(!j_post(&s, (JEvent){J_TAP, 0, -1}));
    event(J_DOWN);
    tap(1);
    tap(2);
    tap(3);
    assert(s.prefs.dnd && s.prefs.brightness == 1 && j_low(&s));
    tap(4);
    assert(s.locked);
    event(J_BACK);
    assert(s.page == J_LOCK);
    event(J_UP);
    assert(!s.locked && s.page == J_HOME);
    j_open(&s, J_SETTINGS);
    tap(0);
    event(J_BACK);
    event(J_BUTTON);
    assert(s.page == J_CONTROL);
}
static void bus(void) {
    reset();
    for (int i = 0; i < J_QUEUE; i++)
        assert(j_post(&s, (JEvent){.kind = J_BACK}));
    assert(!j_post(&s, (JEvent){.kind = J_BUTTON}));
    assert(s.dropped == 1);
    advance(0);
    assert(!s.queued);
    event(J_MESSAGE);
    assert(!s.notices);
    event(J_LINK);
    event(J_MESSAGE);
    assert(s.notices == 1 && s.vibrations == 1);
    s.prefs.dnd = 1;
    for (int i = 0; i < 10; i++)
        event(J_INCOMING);
    assert(s.notices == J_INBOX && s.inbox[0] == N_CALL && s.vibrations == 1);
    event(J_UP);
    tap(0);
    assert(s.page == J_CALL && s.notices == 4);
}
static void lifecycle(void) {
    reset();
    s.prefs.installed = 1;
    for (unsigned i = 0; i < J_COUNT - J_AI; i++) {
        j_open(&s, J_LAUNCHER);
        s.launcher = 0;
        for (unsigned j = 0; j < i / 9; j++)
            event(J_LEFT);
        emit(J_TAP, 40 + 80 * (int)(i % 3), 65 + 70 * (int)(i / 3 % 3));
        assert(s.page == (JPage)(J_AI + i));
        s.app.score = 42;
        event(J_BACK);
        assert(s.app.score == 0);
    }
    assert(s.starts == s.stops && s.starts == J_COUNT - J_AI);
}
static void storage(void) {
    reset();
    uint8_t data[J_RECORD];
    JPrefs out = {0};
    j_open(&s, J_NOTES);
    emit(J_CHAR, 'a', 0);
    tap(2);
    assert(!strcmp(s.prefs.note, "AA"));
    for (int i = 0; i < 100; i++)
        emit(J_CHAR, 'b', 0);
    assert(strlen(s.prefs.note) == 20);
    s.prefs.face = 4;
    s.prefs.grant[P_HOME] = 1;
    j_encode(&s.prefs, data);
    assert(j_decode(&out, data) && !memcmp(&out, &s.prefs, sizeof out));
    for (int i = 0; i < J_RECORD; i++) {
        data[i] ^= 1;
        assert(!j_decode(&out, data));
        data[i] ^= 1;
    }
    memset(data + 32, 0, 32);
    assert(!j_decode(&out, data));
    s.prefs.face = 99;
    j_encode(&s.prefs, data);
    assert(!j_decode(&out, data) && out.face == 4);
}
static void power_sensors(void) {
    reset();
    unsigned steps = s.health.steps;
    advance(10000);
    assert(s.health.steps > steps && s.health.oxygen <= 100);
    emit(J_BATTERY, 14, 0);
    assert(j_low(&s) && s.inbox[0] == N_LOW);
    advance(8000);
    assert(!s.awake);
    event(J_RAISE);
    assert(s.awake && s.active_ms == 18000);
    advance(3000000);
    assert(s.used > 0 && s.sleep_ms > 0);
    emit(J_BATTERY, 0, 0);
    event(J_BUTTON);
    assert(!s.awake && !s.linked);
    emit(J_BATTERY, 80, 0);
    event(J_BUTTON);
    assert(s.awake && !j_low(&s));
}
static void automation(void) {
    assert(j_init(&s, 0, 2026, 12, 1, 79199));
    j_open(&s, J_RULES);
    tap(1);
    advance(1000);
    assert(s.prefs.dnd);
    tap(2);
    event(J_LINK);
    assert(!s.prefs.dnd && s.page == J_WIDGETS);
}
static void actions(void) {
    reset();
    event(J_LINK);
    static const JPage pages[] = {J_AI,  J_REPLY, J_CALENDAR, J_NAV,    J_PC,   J_HOMEKIT,
                                  J_SOS, J_MEDIA, J_WEATHER,  J_CAMERA, J_FIND, J_CALL};
    for (unsigned i = 0; i < P_STEPS; i++) {
        JPermission p = (JPermission)i;
        if (p == P_REPLY)
            event(J_MESSAGE);
        if (p == P_CALL)
            event(J_INCOMING);
        j_open(&s, pages[i]);
        assert(!j_request(&s, p));
        tap(4);
        assert(s.permission == i && s.page == J_PRIVACY);
        tap(1);
        assert(s.prefs.grant[i]);
        assert(!j_request(&s, p));
        tap(4);
        assert(s.page == pages[i]);
        if (p == P_REPLY)
            tap(2);
        if (p == P_SOS) {
            tap(3);
            assert(s.confirm_until && s.requests == i);
        }
        tap(3);
        assert(s.requests == i + 1);
        if (p == P_REPLY)
            assert(s.last_reply == 3 && !j_request(&s, p));
        if (p == P_AI || p == P_WEATHER || p == P_CALENDAR || p == P_LOCATION)
            assert(s.choice == 1);
    }
    assert(s.playing && s.lamp && s.shots == 1 && s.track == 1 && !s.calling);
    j_open(&s, J_PRIVACY);
    tap(3);
    for (int i = 0; i < P_COUNT; i++)
        assert(!s.prefs.grant[i]);
}
static void expired(void) {
    reset();
    event(J_LINK);
    event(J_MESSAGE);
    s.prefs.grant[P_REPLY] = 1;
    advance(61000);
    event(J_BUTTON);
    j_open(&s, J_REPLY);
    assert(!j_request(&s, P_REPLY));
    j_open(&s, J_SOS);
    s.prefs.grant[P_SOS] = 1;
    tap(3);
    advance(5001);
    tap(3);
    assert(!s.requests);
    event(J_LINK);
    event(J_LINK);
    tap(3);
    assert(!s.requests);
    event(J_SLEEP);
    assert(!j_request(&s, P_SOS));
    event(J_BUTTON);
    tap(3);
    assert(!s.requests);
}
static void installation(void) {
    reset();
    j_open(&s, J_INSTALL);
    assert(!j_install(&s, J_APP_BYTES + 1, 1, P_STEPS) && !j_install(&s, 64, 2, P_STEPS));
    assert(!j_install(&s, 64, 1, P_SOS));
    tap(3);
    assert(s.prefs.installed);
    tap(4);
    assert(s.page == J_CUSTOM);
    assert(!j_request(&s, P_STEPS));
    s.prefs.grant[P_STEPS] = 1;
    assert(j_request(&s, P_STEPS));
    j_open(&s, J_INSTALL);
    tap(3);
    assert(!s.prefs.installed && !s.prefs.grant[P_STEPS]);
    tap(4);
    assert(s.page == J_INSTALL);
}
static void local_apps(void) {
    reset();
    j_open(&s, J_CALC);
    for (const char *q = "12*9="; *q; q++)
        emit(J_CHAR, *q, 0);
    assert(s.app.value == 108);
    for (const char *q = "/0="; *q; q++)
        emit(J_CHAR, *q, 0);
    assert(s.toast);
    j_open(&s, J_GAME);
    emit(J_TAP, 40, 120);
    assert(s.app.score == 1 && s.app.target != 0);
    j_open(&s, J_WALLET);
    tap(2);
    assert(s.wallet == 1);
    j_open(&s, J_CALENDAR);
    tap(2);
    advance(60000);
    assert(s.inbox[0] == N_REMINDER);
    for (int i = 0; i < 2; i++) {
        j_open(&s, i ? J_WORKOUT : J_STOPWATCH);
        tap(2);
        advance(1234);
        tap(2);
        assert((i ? s.work_elapsed : s.watch_elapsed) == 1234);
        tap(3);
    }
    j_open(&s, J_BREATHE);
    char buf[32];
    const char *prompt = j_option(&s, 1, buf);
    advance(4000);
    assert(strcmp(prompt, j_option(&s, 1, buf)) != 0);
    j_open(&s, J_DIAG);
    assert(strstr(j_option(&s, 0, buf), "STATE"));
    j_open(&s, J_ENERGY);
    assert(strstr(j_option(&s, 0, buf), "CHARGE"));
}
static unsigned rows, fail;
static uint32_t hash;
static bool power(void *ctx, bool on) {
    (void)ctx;
    (void)on;
    rows = 0;
    hash = 2166136261u;
    return true;
}
static bool write_row(void *ctx, uint16_t y, const uint16_t *px, uint16_t count) {
    (void)ctx;
    assert(count == OP_WIDTH && y == rows && y < OP_HEIGHT);
    for (unsigned x = 0; x < count; x++)
        hash = (hash ^ px[x]) * 16777619u;
    return ++rows != fail;
}
static const OpDisplay display = {NULL, write_row, power};
static void rendering(void) {
    reset();
    uint32_t hashes[J_FACES];
    for (unsigned i = 0; i < J_FACES; i++) {
        j_open(&s, J_FACES_PAGE);
        tap(1);
        tap(4);
        assert(s.prefs.face == (i + 1) % 8);
        advance(150);
        assert(j_draw(&s, &display) && rows == OP_HEIGHT);
        hashes[i] = hash;
        for (unsigned j = 0; j < i; j++)
            assert(hash != hashes[j]);
    }
    j_open(&s, J_THEMES_PAGE);
    tap(2);
    assert(s.prefs.theme == 2);
    j_open(&s, J_DESIGN);
    tap(0);
    tap(2);
    tap(3);
    tap(4);
    assert(s.prefs.clock12 && s.prefs.day_first && s.prefs.widget == 1);
    s.prefs.saver = 1;
    advance(200);
    assert(j_draw(&s, &display) && s.dirty);
    advance(400);
    fail = 123;
    assert(!j_draw(&s, &display) && s.dirty && s.failures == 1);
    fail = 0;
    assert(j_draw(&s, &display) && !s.dirty && rows == OP_HEIGHT);
    event(J_SLEEP);
    assert(j_draw(&s, &display) && !rows);
}
static void all_screens(void) {
    reset();
    s.prefs.installed = 1;
    for (unsigned i = 0; i < J_COUNT; i++) {
        s.locked = false;
        j_open(&s, (JPage)i);
        advance(600);
        assert(j_draw(&s, &display) && !s.dirty && rows == OP_HEIGHT);
    }
}
int main(void) {
    timekeeping();
    input();
    bus();
    lifecycle();
    storage();
    power_sensors();
    automation();
    actions();
    expired();
    installation();
    local_apps();
    rendering();
    all_screens();
    puts("13 JARVIS checks passed");
    return 0;
}
