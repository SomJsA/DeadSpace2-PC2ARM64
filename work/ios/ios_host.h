#pragma once
#include <stdint.h>
#include <stddef.h>
#include <time.h>
#include <pthread.h>
#include <sys/mman.h>
#include <sys/socket.h>
#include <errno.h>
#include <stdatomic.h>
#include <mach/mach_time.h>
#ifndef MAP_NORESERVE
#define MAP_NORESERVE 0
#endif
#ifndef TIMER_ABSTIME
#define TIMER_ABSTIME 1
#endif
#define FUTEX_WAIT 0
#define FUTEX_WAKE 1
int ios_wait_word(uint32_t *,int,uint32_t);
int ios_sleep_until(clockid_t,int,const struct timespec *,struct timespec *);
#define clock_nanosleep ios_sleep_until
void ios_gate(void);
void ios_render_begin(void);
void ios_render_end(void);
int ios_poll(int (*poll)(int),int);
void ios_running(int);
_Noreturn void ios_finished(int);
void ios_did_finish(int);
int ios_has_context(void);
int ios_open_surface(void);
uint32_t ios_target_format(uint32_t input);
uint32_t ios_framebuffer(int *,int *);
void ios_present(void);
void ios_trace(const char *,...) __attribute__((format(printf,1,2)));
void void_audio_output(const int16_t *,uint32_t);
int32_t void_audio_output_queued(void);
int void_host_main(const char *,const char *,int);
void void_files_set_cache(const char *);
void void_power_android_snapshot(int,int,int,int,int);
int void_input_touchpad_set(int,uint32_t,uint32_t,uint32_t,int,int,int,int);
extern int ds2_severed_content,ds2_anisotropy,ds2_use_addons,ds2_skip_intro,ds2_fix_input_history;
void ios_swipe(float,float);
