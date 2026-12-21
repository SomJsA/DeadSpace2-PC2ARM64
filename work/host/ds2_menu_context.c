#include "host.h"
#include <stdatomic.h>

enum {
    GAME_RUNNING = 1,
    GAME_PAUSED = 2,
    FRONTEND_OPEN = 4,
    PAUSE_SCREEN_OPEN = 8,
    SAVE_PAGE_OPENING = 16,
    SAVE_PAGE_READY = 32
};

enum {
    TOUCH_SHOW_MENU = 1,
    TOUCH_ENTERED_GAMEPLAY = 2,
    TOUCH_OPENED_PAUSE = 4
};

static _Atomic unsigned game_menu_state;
/* PlayerSaveSM is aligned, so the low two bits can carry the input phase. */
static _Atomic uint32_t game_save_page;

static int menu_object_readable(uint32_t address, uint32_t bytes)
{
    return address >= 0x10000u && !(address & 3u) && address <= UINT32_MAX - bytes &&
           void_vm_readable(address, bytes);
}

/* Events registered by playerSaveStateTable in the pinned executable. */
void ds2_game_save_page_event(uint32_t machine, unsigned event)
{
    if (!menu_object_readable(machine, 4) || MEM32(machine) != 0x01b5c9e0) return;

#ifdef DS2_SAVE_TRACE
    static unsigned last_event, reports;
    if (event != last_event && reports < 48) {
        last_event = event;
        ++reports;
        void_log("[save-trace] PlayerSaveSM event=%02x state=%u logic=%u",
                 event, MEM32(machine + 0xc), MEM32(0x0204d414));
    }
#endif
    const uint32_t previous = atomic_load_explicit(&game_save_page, memory_order_relaxed);
    const uint32_t owner = previous & ~3u;
    uint32_t next = previous;
    switch (event) {
    case 0x17: /* intro */
    case 0x1e: /* menuIntro */
    case 0x20: /* loading */
        if (!owner || owner == machine) next = machine | 1u;
        break;
    case 0x19: /* menu */
    case 0x26: /* hardcore_save */
    case 0x27: /* hardcore_empty */
        if (!owner || owner == machine) next = machine | 2u;
        break;
    case 0x1d: /* exiting */
    case 0x1f:
    case 0x21:
        if (owner == machine) next = machine | 1u;
        break;
    case 0x100: /* destruction */
        if (owner == machine) next = 0;
        break;
    }
    if (next != previous) {
        atomic_store_explicit(&game_save_page, next, memory_order_relaxed);
        void_log("[input-save] PlayerSaveSM event=%02x phase=%u", event, next & 3u);
    }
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
        atomic_store_explicit(&game_save_page, 0, memory_order_relaxed);
    }

    /* UIComponentManager owns SP10 at +0xca0. Its Show/Hide methods write +0x226. */
    const uint32_t manager = MEM32(0x02089c3c);
    if (menu_object_readable(manager, 0xec7) && MEM32(manager + 0xca0) == 0x01b384b0 &&
        MEM8(manager + 0xec6) == 1) {
        state |= PAUSE_SCREEN_OPEN;
    }

    if (logic == 2 && (atomic_load_explicit(&game_menu_state, memory_order_relaxed) & GAME_PAUSED) &&
        atomic_exchange_explicit(&game_save_page, 0, memory_order_relaxed)) {
        void_log("[input-save] gameplay resumed");
    }

    if (atomic_exchange_explicit(&game_menu_state, state, memory_order_relaxed) != state)
        void_log("[input-menu] logic=%u frontend=%u pauseScreen=%u savePage=%u", logic,
                 !!(state & FRONTEND_OPEN), !!(state & PAUSE_SCREEN_OPEN),
                 atomic_load_explicit(&game_save_page, memory_order_relaxed) & 3u);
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
    unsigned game = atomic_load_explicit(&game_menu_state, memory_order_relaxed);
    if (!(game & FRONTEND_OPEN)) {
        const unsigned phase = atomic_load_explicit(&game_save_page, memory_order_relaxed) & 3u;
        if (phase) game |= phase == 1 ? SAVE_PAGE_OPENING : SAVE_PAGE_READY;
    }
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
