#pragma once
#include <stdint.h>
#include <stdatomic.h>
#include <string.h>
enum { PCM_CAPACITY=8192 };
typedef struct {
    _Atomic uint32_t writePos,readPos;
    int16_t samples[PCM_CAPACITY*2];
} PCMQueue;
static inline uint32_t pcm_count(PCMQueue *q){
    uint32_t r=atomic_load_explicit(&q->readPos,memory_order_acquire);
    uint32_t available=atomic_load_explicit(&q->writePos,memory_order_acquire)-r;
    return available<=PCM_CAPACITY?available:0;
}
static inline int pcm_put(PCMQueue *q,const int16_t *p,uint32_t count){
    uint32_t w=atomic_load_explicit(&q->writePos,memory_order_relaxed);
    uint32_t used=w-atomic_load_explicit(&q->readPos,memory_order_acquire);
    if(used>PCM_CAPACITY||count>PCM_CAPACITY-used) return 0;
    uint32_t off=w%PCM_CAPACITY,tail=PCM_CAPACITY-off;
    if(tail>count) tail=count;
    memcpy(q->samples+off*2,p,tail*4);
    if(count>tail) memcpy(q->samples,p+2*tail,(count-tail)*4);
    atomic_store_explicit(&q->writePos,w+count,memory_order_release);
    return 1;
}
static inline uint32_t pcm_read(PCMQueue *q,int16_t *p,uint32_t count){
    uint32_t r=atomic_load_explicit(&q->readPos,memory_order_relaxed);
    uint32_t n=atomic_load_explicit(&q->writePos,memory_order_acquire)-r;
    if(n>count)n=count;
    uint32_t off=r%PCM_CAPACITY,tail=PCM_CAPACITY-off;
    if(tail>n)tail=n;
    memcpy(p,q->samples+2*off,tail*4);
    if(n>tail)memcpy(p+2*tail,q->samples,(n-tail)*4);
    if(n<count)memset(p+2*n,0,4*(count-n));
    atomic_store_explicit(&q->readPos,r+n,memory_order_release);
    return n;
}
static inline void pcm_discard(PCMQueue *q){
    atomic_store(&q->readPos,atomic_load(&q->writePos));
}
