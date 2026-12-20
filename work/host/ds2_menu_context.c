#include "host.h"
#include <stdatomic.h>

enum {
    GAME_RUNNING = 1,
    GAME_PAUSED = 2,
    FRONTEND_OPEN = 4,
    PAUSE_SCREEN_OPEN = 8
};

enum {
    TOUCH_SHOW_MENU = 1,
    TOUCH_ENTERED_GAMEPLAY = 2,
    TOUCH_OPENED_PAUSE = 4
};

static _Atomic unsigned game_menu_state;

static int menu_object_readable(uint32_t address, uint32_t bytes)
{
    return address >= 0x10000u && !(address & 3u) && address <= UINT32_MAX - bytes &&
           void_vm_readable(address, bytes);
}

/* Called on the guest logic thread after applying the next running/paused state. */
void ds2_game_menu_tick(void)
{
    const unsigned logic = MEM32(0x0204d414);
    unsigned state = logic == 2 ? GAME_RUNNING : logic == 1 ? GAME_PAUSED : 0;

    /* IsFrontend reads these two values in the pinned PC executable. */
    const uint32_t services = MEM32(0x0201c0e4);
    if (menu_object_readable(services, 0x3c) &&
        (MEM32(services + 0x38) & 4u) && MEM32(0x02089c38)) {
        state |= FRONTEND_OPEN;
    }

    /* UIComponentManager owns SP10 at +0xca0. Its Show/Hide methods write +0x226. */
    const uint32_t manager = MEM32(0x02089c3c);
    if (menu_object_readable(manager, 0xec7) && MEM32(manager + 0xca0) == 0x01b384b0 &&
        MEM8(manager + 0xec6) == 1) {
        state |= PAUSE_SCREEN_OPEN;
    }

    if (atomic_exchange_explicit(&game_menu_state, state, memory_order_relaxed) != state)
        void_log("[input-menu] logic=%u frontend=%u pauseScreen=%u", logic,
                 !!(state & FRONTEND_OPEN), !!(state & PAUSE_SCREEN_OPEN));
}

static unsigned touch_layout(int live_pane, unsigned previous, unsigned game)
{
    const unsigned entered = previous & TOUCH_ENTERED_GAMEPLAY;
    if (game & FRONTEND_OPEN) return TOUCH_SHOW_MENU;
    if ((game & PAUSE_SCREEN_OPEN) ||
        ((previous & TOUCH_OPENED_PAUSE) && !(game & GAME_RUNNING))) {
        return entered | TOUCH_SHOW_MENU | TOUCH_OPENED_PAUSE;
    }
    if (live_pane >= 0 || entered) return TOUCH_ENTERED_GAMEPLAY;
    return TOUCH_SHOW_MENU;
}

/* The upper bits are diagnostics. Only the low layout bits feed the next decision. */
unsigned ds2_touch_context(int live_pane, unsigned previous)
{
    const unsigned game = atomic_load_explicit(&game_menu_state, memory_order_relaxed);
    return touch_layout(live_pane, previous, game) | (game << 8);
}

#ifdef __ANDROID__
#include <jni.h>

JNIEXPORT jint JNICALL Java_io_github_ds2port_GameActivity_nativeMenuLayout(
    JNIEnv *env, jobject activity, jint live_pane, jint previous)
{
    (void)env;
    (void)activity;
    return (jint)ds2_touch_context(live_pane, (unsigned)previous);
}
#endif
