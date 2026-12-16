/* Touch movement and a physical gamepad (input.c) enter the original XInput
 * consumer in slot zero; its rumble goes back to the gamepad. */
#include "host.h"

extern int void_input_touch_pad(uint32_t index, uint8_t out[16]);
extern int void_input_pad_connected(uint32_t index);
extern void void_input_pad_rumble(uint32_t index, uint16_t left, uint16_t right);

static uint32_t xinput_disconnected(void)
{
    if (ARG(0) > 3 || !ARG(1)) return 160; /* ERROR_BAD_ARGUMENTS; preserves LastError. */
    /* A disconnected slot never writes its XINPUT_STATE. Native XInput1_3
     * validates these arguments first and clears LastError on this path. */
    void_set_last_error(0);
    return 1167; /* ERROR_DEVICE_NOT_CONNECTED */
}
WINAPI_ORDINAL("xinput1_3.dll", XInputGetState, 2, 2)
{
    if (ARG(0) > 3 || !ARG(1)) return 160;
    if (ARG(0) == 0) port_game_frame();   /* the game thread, once a frame */
    uint8_t state[16];
    if (!void_input_touch_pad(ARG(0), state)) return xinput_disconnected();
    if (!void_vm_writable(ARG(1), 16)) return 998;
    memcpy(GPTR(ARG(1)), state, 16);
    /* Record proof of consumption by the lifted game, not just JNI events. */
    static __thread unsigned samples, previous;
    unsigned mode = ((state[8] || state[9] || state[10] || state[11]) ? 1u : 0u)
                  | ((state[5] & 1u) ? 2u : 0u)
                  | ((state[12] || state[13] || state[14] || state[15]) ? 4u : 0u);
    if (mode != previous || (samples < 12 && (state[4] || state[5] || state[6] || state[7]))) {
        previous = mode;
        ++samples;
        void_log("[ds2-pad] poll buttons=%04x lt=%u rt=%u left=%d,%d right=%d,%d",
                 MEM16(ARG(1)+4), state[6], state[7], (int16_t)MEM16(ARG(1)+8),
                 (int16_t)MEM16(ARG(1)+10), (int16_t)MEM16(ARG(1)+12), (int16_t)MEM16(ARG(1)+14));
    }
    void_set_last_error(0);
    return 0;
}
WINAPI_ORDINAL("xinput1_3.dll", XInputSetState, 3, 2)
{
    if (ARG(0) > 3 || !ARG(1)) return 160;
    if (!void_input_pad_connected(ARG(0))) return xinput_disconnected();
    if (!void_vm_readable(ARG(1), 4)) return 998;
    /* XINPUT_VIBRATION: wLeftMotorSpeed, wRightMotorSpeed. The Android side
     * drives the physical gamepad's motors with them, never the phone's. */
    void_input_pad_rumble(ARG(0), MEM16(ARG(1)), MEM16(ARG(1) + 2));
    void_set_last_error(0);
    return 0;
}

/* DS2 imports ordinal 4 when a pad is connected. Win32 XINPUT_CAPABILITIES
 * has a four-byte header, a 12-byte gamepad and two unsupported motors. */
WINAPI_ORDINAL("xinput1_3.dll", XInputGetCapabilities, 4, 3)
{
    uint32_t slot = ARG(0), flags = ARG(1), caps = ARG(2);
    if (slot > 3 || flags > 1 || !caps) return 160;
    if (!void_input_pad_connected(slot)) {
        void_set_last_error(0);
        return 1167;
    }
    if (!void_vm_writable(caps, 20)) return 998;
    memset(GPTR(caps), 0, 20);
    MEM8(caps) = MEM8(caps + 1) = 1;
    MEM16(caps + 4) = 0xf3ff;
    MEM8(caps + 6) = MEM8(caps + 7) = 255;
    for (unsigned i = 8; i < 16; i += 2) MEM16(caps + i) = 0xffff;
    void_set_last_error(0);
    return 0;
}
