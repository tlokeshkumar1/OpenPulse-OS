#include "jarvis.h"
#include <string.h>
_Static_assert(sizeof(JPrefs) <= J_RECORD - 5, "prefs too large");
static uint32_t crc(const uint8_t *data) {
    uint32_t sum = UINT32_MAX;
    for (unsigned i = 0; i < J_RECORD - 4; i++) {
        sum ^= data[i];
        for (int bit = 0; bit < 8; bit++)
            sum = (sum >> 1) ^ ((sum & 1u) ? 0xedb88320u : 0u);
    }
    return ~sum;
}
void j_encode(const JPrefs *p, uint8_t out[J_RECORD]) {
    memset(out, 0, J_RECORD);
    out[0] = 1;
    memcpy(out + 1, p, sizeof *p);
    uint32_t sum = crc(out);
    for (int i = 0; i < 4; i++)
        out[J_RECORD - 4 + i] = (uint8_t)(sum >> (8 * i));
}
bool j_decode(JPrefs *p, const uint8_t in[J_RECORD]) {
    if (in[0] != 1)
        return false;
    uint32_t sum = crc(in);
    for (int i = 0; i < 4; i++)
        if (in[J_RECORD - 4 + i] != (uint8_t)(sum >> (8 * i)))
            return false;
    JPrefs q;
    memcpy(&q, in + 1, sizeof q);
    if (q.face >= J_FACES || q.theme >= J_THEMES || q.widget > 2 || q.clock12 > 1 ||
        q.day_first > 1 || q.animation > 1 || q.brightness < 1 || q.brightness > 4 ||
        q.haptic > 1 || q.raise > 1 || q.dnd > 1 || q.saver > 1 || q.button > 3 ||
        q.installed > 1 || q.automation > 2 || q.note[20])
        return false;
    for (int i = 0; i < P_COUNT; i++)
        if (q.grant[i] > 1)
            return false;
    *p = q;
    return true;
}
