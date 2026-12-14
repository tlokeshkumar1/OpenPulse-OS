#include "jarvis.h"
const char *const j_permissions[P_COUNT] = {
    "ASSISTANT",  "QUICK REPLY", "CALENDAR",   "LOCATION", "PC MEDIA",
    "LIGHTS",     "EMERGENCY",   "MUSIC",      "WEATHER",  "CAMERA",
    "FIND PHONE", "CALL REJECT", "STEP ACCESS"};
const char *const j_notices[N_COUNT] = {
    "ALEX - MEET AT 5", "SAM - CALLING", "TIMER DONE", "ALARM", "TEAM MEETING", "LOW BATTERY"};
void j_sample(Jarvis *s) {
    unsigned n = j_seconds(s);
    s->health = (JHealth){.steps = n / 6,
                          .heart = 66 + n / 5 % 13,
                          .oxygen = 96 + n / 10 % 4,
                          .stress = 21 + n / 15 % 17,
                          .sleep_minutes = 445,
                          .distance_raw = n / 8,
                          .calories_raw = n / 100,
                          .standing_raw = n / 3600,
                          .duration_raw = n / 480};
}
/* The only service endpoint is this in-memory mock. No radio APIs. */
bool j_request(Jarvis *s, JPermission p) {
    static const JPage allowed[P_COUNT] = {J_AI,      J_REPLY, J_CALENDAR, J_NAV,     J_PC,
                                           J_HOMEKIT, J_SOS,   J_MEDIA,    J_WEATHER, J_CAMERA,
                                           J_FIND,    J_CALL,  J_CUSTOM};
    static const char *const results[P_COUNT] = {
        "SIM - ALL CLEAR", "SIM REPLY OK",     "SIM SYNC OK",        "RIGHT IN 120 M",
        "SIM PLAY PAUSE",  "SIM LIGHT TOGGLE", "SIM ONLY - NO CALL", "SIM TRACK NEXT",
        "SIM SUN 24 C",    "SIM SHUTTER",      "SIM PHONE RING",     "SIM REJECTED",
        "STEPS GRANTED"};
    if ((unsigned)p >= P_COUNT || !s->awake || s->locked || s->page != allowed[p] ||
        (p == P_STEPS && !s->prefs.installed)) {
        s->denied++;
        return false;
    }
    if (!s->prefs.grant[p]) {
        s->permission = p;
        s->denied++;
        j_toast(s, "GRANT IN PRIVACY");
        return false;
    }
    if (p != P_STEPS && !s->linked) {
        s->denied++;
        j_toast(s, "PHONE OFFLINE");
        return false;
    }
    if (p == P_REPLY && (s->now >= s->reply_until || s->choice >= 3)) {
        s->denied++;
        j_toast(s, "NO REPLY ACTION");
        return false;
    }
    if (p == P_CALL && !s->calling) {
        j_toast(s, "NO ACTIVE CALL");
        return false;
    }
    if (p == P_SOS && (!s->confirm_until || s->now >= s->confirm_until)) {
        s->confirm_until = s->now + 5000;
        j_toast(s, "TAP AGAIN - DEMO");
        return false;
    }
    s->confirm_until = 0;
    s->requests++;
    if (p == P_CALL)
        s->calling = false;
    if (p == P_REPLY) {
        s->last_reply = s->choice + 1;
        s->reply_until = 0;
    }
    if (p == P_HOME)
        s->lamp = !s->lamp;
    if (p == P_PC)
        s->playing = !s->playing;
    if (p == P_CAMERA)
        s->shots++;
    if (p == P_MEDIA)
        s->track = (s->track + 1) % 5;
    if (p == P_LOCATION)
        s->choice = s->choice % 3 + 1;
    if (p == P_WEATHER || p == P_CALENDAR || p == P_AI || p == P_STEPS)
        s->choice = 1;
    if (p != P_LOCATION && p != P_AI)
        j_toast(s, results[p]);
    return true;
}
