/* ARM64 command-line bring-up; the guest instructions are compiled ahead of time. */
#define _GNU_SOURCE
#include "host.h"
#include <errno.h>
#include <strings.h>
#include <sys/stat.h>
#include <unistd.h>

/* Only the launcher can select the optional local data layer. No Windows plug-ins. */
int ds2_severed_content, ds2_anisotropy, ds2_use_addons, ds2_skip_intro, ds2_fix_input_history;

/* Match the logo only. Pass its terminating NUL to the original movie player. */
uint32_t ds2_intro_movie(uint32_t movie)
{
    if (!ds2_skip_intro || !movie) return movie;
    const char *name = (const char *)GPTR(movie);
    const char *logo = "trio_frontend.vp6";
    size_t len = strnlen(name, 512), n = strlen(logo);
    if (len < 512 && len >= n && (len == n || name[len-n-1] == '/' || name[len-n-1] == '\\') &&
            !strncasecmp(name + len - n, logo, n))
        return movie + (uint32_t)len;
    return movie;
}

int ds2_episode_args(uint32_t *args)
{
    if (!ds2_severed_content) return 0;
    static const char *const values[] = {
        "Dead Space 2: Severed", "Start the Severed campaign.",
        "pdlc1_ch01_mng", "pdlc1_ch01_mng.str", "XONTREALPR_CB22182_E50854D_v3"
    };
    for (int i = 0; i < 5; ++i) {
        args[i] = void_gstrdup(values[i]);
        if (!args[i]) {
            while (i) void_gfree(args[--i]);
            return 0;
        }
    }
    return 1;
}

void ds2_episode_done(uint32_t *args, uint32_t count)
{
    for (int i = 0; i < 5; ++i) void_gfree(args[i]);
    void_log("[ds2-content] Severed episode registered, total=%u", count);
}

int void_modules_start(void);
void void_files_std_init(void);
extern void void_crash_exit(uint32_t code);
extern void void_site_cache_init(void);
#ifdef VOID_FUNCTION_COVERAGE
extern int void_function_coverage_start(const char *userdata);
#endif

void void_process_exit(uint32_t code, int run_detach)
{
    if (run_detach) void_modules_detach_all(1);
    void_log("[host] process exit %u", code);
    void_log_flush();
    void_crash_exit(code);
    _exit((int)code);
}

int void_host_main(const char *game, const char *data, int selftest)
{
    setvbuf(stderr, NULL, _IONBF, 0);
    void_install_fault_handlers();
    if (mkdir(data, 0775) && errno != EEXIST) {
        fprintf(stderr, "cannot create userdata %s: %s\n", data, strerror(errno));
        return 66;
    }
    char log_path[1024];
    if (snprintf(log_path, sizeof log_path, "%s/" PORT_LOG_FILE, data) >= (int)sizeof log_path) return 64;
    void_log_open(log_path);
#ifdef VOID_FUNCTION_COVERAGE
    if (!void_function_coverage_start(data)) return 69;
#endif
    void_log("[host] ARM64 static host (" PORT_GAME_NAME "): game=%s data=%s", game, data);
    if (!void_guest_reserve()) return 65;
    void_threads_init();
    void_dispatch_init();
    if (!void_files_init(game, data)) return 66;
    if (ds2_use_addons) {
        char overlay[1024];
        int n = snprintf(overlay, sizeof overlay, "%s/Addons", data);
        if (n < 0 || (size_t)n >= sizeof overlay) return 66;
        void_files_set_overlay(overlay);
        void_log("[ds2-content] mounting %s over %s", overlay, game);
    } else {
        void_files_port_texts();
    }
    void_files_std_init();
    if (!void_modules_init(NULL)) return 67;
    void_site_cache_init();
    void_machine_enter();
    if (!void_modules_start()) return 68;
    uint32_t base = void_module_exe_base();
    uint32_t entry = base + MEM32(base + MEM32(base + 0x3C) + 0x28);
    if (!void_dispatch_find(entry)) void_lift_trap(entry, "PE entry has no statically compiled function");
    if (selftest) {
        uint32_t block = void_galloc(32);
        if (!block || !void_vm_writable(block, 32)) void_fatal("guest heap selftest failed");
        MEM32(block) = 0x12345678u;
        if (MEM32(block) != 0x12345678u) void_fatal("guest memory selftest failed");
        void_gfree(block);
        void_log("[selftest] PE binding, DLL/TLS startup, guest heap and static entry lookup PASS; game entry not executed");
        void_machine_leave();
        return 0;
    }
    void_log("[host] starting lifted " PORT_GAME_EXE " at %08X", entry);
    uint32_t result = void_call_guest(entry, 0, NULL, 1);
    void_log("[host] " PORT_GAME_EXE " entry returned %08X", result);
    void_machine_leave();
    return (int)result;
}

#ifndef PORT_ANDROID_APP
/* The command-line build has no window: DXVK (android/dxvk/bridge.cpp) gets none. */
void *void_dxvk_native_window(void) { return NULL; }

int main(int argc, char **argv)
{
    const char *game = PORT_GAME_STORAGE "/game", *data = PORT_GAME_STORAGE "/userdata";
    int selftest = 0;
    for (int i = 1; i < argc; ++i) {
        if (!strcmp(argv[i], "--game") && i + 1 < argc) game = argv[++i];
        else if (!strcmp(argv[i], "--data") && i + 1 < argc) data = argv[++i];
        else if (!strcmp(argv[i], "--selftest")) selftest = 1;
        else if (!strcmp(argv[i], "-v")) void_verbose = 1;
        else { fprintf(stderr, "unknown or incomplete option %s\n", argv[i]); return 64; }
    }
    int code = void_host_main(game, data, selftest);
    void_process_exit((uint32_t)code, 0);
}
#endif
