#include "ios_host.h"
#include <stdlib.h>
#include <unistd.h>
#include <dispatch/dispatch.h>

/* The compare and sleep have the same lock as the notification. A shared
 * bucket may contain several unrelated words, so wake every waiter and let
 * the existing acquisition loops recheck their own word. */
typedef struct { pthread_mutex_t mu; pthread_cond_t cv; } Word;
static Word buckets[128];
static pthread_once_t once=PTHREAD_ONCE_INIT;
static void init_words(void) {
    for(unsigned i=0;i<128;i++){
        pthread_mutex_init(&buckets[i].mu,NULL);
        pthread_cond_init(&buckets[i].cv,NULL);
    }
}
int ios_wait_word(uint32_t *word,int op,uint32_t expected) {
    pthread_once(&once,init_words);
    Word *w=&buckets[((uintptr_t)word>>2)&127];
    pthread_mutex_lock(&w->mu);
    if(op==FUTEX_WAIT){
        if(__atomic_load_n(word,__ATOMIC_ACQUIRE)==expected) pthread_cond_wait(&w->cv,&w->mu);
    } else pthread_cond_broadcast(&w->cv);
    pthread_mutex_unlock(&w->mu);
    return 0;
}
int ios_sleep_until(clockid_t clock,int flags,const struct timespec *end,struct timespec *rem) {
    struct timespec now,delay=*end;
    if(flags==TIMER_ABSTIME) {
        clock_gettime(clock,&now);
        delay.tv_sec-=now.tv_sec;
        if((delay.tv_nsec-=now.tv_nsec)<0) {delay.tv_sec--; delay.tv_nsec+=1000000000L;}
        if(delay.tv_sec<0) return 0;
    }
    return nanosleep(&delay,rem) ? errno : 0;
}
static pthread_mutex_t gateMu=PTHREAD_MUTEX_INITIALIZER, glMu=PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t wake=PTHREAD_COND_INITIALIZER;
static _Atomic int running,finished;
void ios_running(int yes) {
    pthread_mutex_lock(&gateMu);
    atomic_store(&running,yes&&!atomic_load(&finished));
    if(yes) pthread_cond_broadcast(&wake);
    pthread_mutex_unlock(&gateMu);
    if (!yes) {
        pthread_mutex_lock(&glMu);
        pthread_mutex_unlock(&glMu);
    }
}
void ios_gate(void) {
    if(atomic_load_explicit(&running,memory_order_acquire)) return;
    pthread_mutex_lock(&gateMu);
    while(!atomic_load(&running)) pthread_cond_wait(&wake,&gateMu);
    pthread_mutex_unlock(&gateMu);
}
void ios_render_begin(void) {
    for(;;){
        ios_gate();
        pthread_mutex_lock(&glMu);
        if(atomic_load(&running)) return;
        pthread_mutex_unlock(&glMu);
    }
}
void ios_render_end(void) { pthread_mutex_unlock(&glMu); }
int ios_poll(int (*poll)(int),int idle){
    ios_render_begin();
    int result=poll(idle);
    ios_render_end();
    return result;
}
static void on_finish(void *p) {ios_did_finish((int)(intptr_t)p);}
_Noreturn void ios_finished(int code) {
    if(!atomic_exchange(&finished,1)){
        atomic_store(&running,0);
        dispatch_async_f(dispatch_get_main_queue(),(void *)(intptr_t)code,on_finish);
    }
    pthread_exit(NULL);
    __builtin_unreachable();
}
void void_adpf_work_end(void) {}
int void_android_display_size(int *w,int *h){ *w=1280; *h=720; return 1; }
int void_android_render_ready(void){return atomic_load(&running);}
void void_android_load_ready(void){}
uint64_t void_audio_pause_state(void){return !atomic_load(&running);}
