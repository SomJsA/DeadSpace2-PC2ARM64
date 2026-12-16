#import <UIKit/UIKit.h>
#import <AVFoundation/AVFoundation.h>
#import <AudioToolbox/AudioToolbox.h>
#include "ios_host.h"
#include "pcm_fifo.h"

/* Main-thread session owner, single DirectSound producer, one serial AudioQueue consumer.
   Restore the previous session only if the current settings still belong to our game. */
static PCMQueue audio;
static AudioQueueRef output;
static AVAudioSessionCategory priorCategory;
static AVAudioSessionMode priorMode;
static AVAudioSessionCategoryOptions priorOptions;
static NSMutableArray *observations;
static BOOL blocked,foreground;
static _Atomic int accepting;
static _Atomic uint64_t buffers,underruns,signals,dropped;
static _Atomic int refillError;

void void_audio_output(const int16_t *frames,uint32_t count) {
    if(!atomic_load_explicit(&accepting,memory_order_acquire)) return;
    if(!pcm_put(&audio,frames,count)) atomic_fetch_add(&dropped,count);
}
int32_t void_audio_output_queued(void) {
    return atomic_load(&accepting) ? (int32_t)pcm_count(&audio) : -1;
}
static void fill(void *ctx,AudioQueueRef q,AudioQueueBufferRef buf) {
    int16_t *pcm=buf->mAudioData;
    uint32_t got=pcm_read(&audio,pcm,480);
    if(got<480) atomic_fetch_add(&underruns,1);
    int signal=0;
    for(uint32_t i=0;i<got*2;i++) signal|=pcm[i];
    if(signal) atomic_fetch_add(&signals,1);
    buf->mAudioDataByteSize=480*4;
    OSStatus e=AudioQueueEnqueueBuffer(q,buf,0,NULL);
    if(e) atomic_store(&refillError,e);
    atomic_fetch_add(&buffers,1);
}
static BOOL ours(AVAudioSession *s) {
    return [s.category isEqualToString:AVAudioSessionCategoryPlayback] &&
           [s.mode isEqualToString:AVAudioSessionModeDefault] &&
            s.categoryOptions==AVAudioSessionCategoryOptionMixWithOthers;
}
static void report(const char *event) {
    AVAudioSession *s=AVAudioSession.sharedInstance;
    NSArray<AVAudioSessionPortDescription*> *ports=s.currentRoute.outputs;
    ios_trace("[DSaudio] event=%s category=%s mode=%s ports=%lu port=%s hz=%.0f channels=%ld volume=%.2f",
        event,s.category.UTF8String,s.mode.UTF8String,(unsigned long)ports.count,
        ports.firstObject.portType.UTF8String?:"none",s.sampleRate,(long)s.outputNumberOfChannels,s.outputVolume);
}
void ios_audio_metrics(void){
    if(!observations) return;
    ios_trace("[DSaudio] consumed=%llu nonSilent=%llu short=%llu droppedFrames=%llu queued=%u error=%d",
        (unsigned long long)atomic_load(&buffers),(unsigned long long)atomic_load(&signals),
        (unsigned long long)atomic_load(&underruns),(unsigned long long)atomic_load(&dropped),
        pcm_count(&audio),atomic_load(&refillError));
}
static void close_sink(void){
    atomic_store(&accepting,0);
    if(output) {
        AudioQueueStop(output,true);
        AudioQueueDispose(output,true);
        output=NULL;
    }
    pcm_discard(&audio);
}
static BOOL open_sink(void) {
    AudioStreamBasicDescription fmt={.mSampleRate=48000,.mFormatID=kAudioFormatLinearPCM,
        .mFormatFlags=kAudioFormatFlagIsSignedInteger|kAudioFormatFlagIsPacked,
        .mBytesPerPacket=4,.mFramesPerPacket=1,.mBytesPerFrame=4,.mChannelsPerFrame=2,.mBitsPerChannel=16};
    OSStatus e=AudioQueueNewOutput(&fmt,fill,NULL,NULL,NULL,0,&output);
    atomic_store(&refillError,0);
    for(int i=0;i<3&&!e;i++) {
        AudioQueueBufferRef b=NULL;
        e=AudioQueueAllocateBuffer(output,480*4,&b);
        if(!e) {
            memset(b->mAudioData,0,480*4);
            b->mAudioDataByteSize=480*4;
            e=AudioQueueEnqueueBuffer(output,b,0,NULL);
        }
    }
    if(!e) e=AudioQueueStart(output,NULL);
    if(e) { ios_trace("[DSaudio] open error=%d",(int)e); close_sink(); return NO; }
    atomic_store_explicit(&accepting,1,memory_order_release);
    report("output-ready");
    return YES;
}
static void enable_audio(const char *event) {
    if(!observations || blocked || !foreground) return;
    AVAudioSession *s=AVAudioSession.sharedInstance;
    NSError *a=nil,*b=nil;
    BOOL configured=ours(s)||[s setCategory:AVAudioSessionCategoryPlayback mode:AVAudioSessionModeDefault
                     options:AVAudioSessionCategoryOptionMixWithOthers error:&a];
    BOOL activated=[s setActive:YES error:&b];
    ios_trace("[DSaudio] event=%s configured=%d categoryError=%s/%ld activated=%d activeError=%s/%ld",
        event,configured,a.domain.UTF8String?:"-",(long)a.code,activated,b.domain.UTF8String?:"-",(long)b.code);
    if(activated&&!output) open_sink();
    report("playback");
}
void ios_audio_foreground(BOOL on) {
    foreground=on;
    if(!observations) return;
    if(!on) { ios_audio_metrics(); close_sink(); }
    else enable_audio("foreground");
}
void ios_audio_manual_resume(void){
    if(!observations) return;
    blocked=NO;
    close_sink();
    enable_audio("manual");
}
void ios_audio_start(void){
    NSCAssert(NSThread.isMainThread,@"Audio session must run on main thread");
    if(observations) return;
    AVAudioSession *s=AVAudioSession.sharedInstance;
    priorCategory=[s.category copy]; priorMode=[s.mode copy]; priorOptions=s.categoryOptions;
    report("inherited");
    foreground=YES; blocked=NO;
    observations=[NSMutableArray array];
    NSNotificationCenter *center=NSNotificationCenter.defaultCenter;
    NSOperationQueue *queue=NSOperationQueue.mainQueue;
    [observations addObject:[center addObserverForName:AVAudioSessionInterruptionNotification object:s queue:queue usingBlock:^(NSNotification *n){
        if(!observations) return;
        if([n.userInfo[AVAudioSessionInterruptionTypeKey] unsignedIntegerValue]==AVAudioSessionInterruptionTypeBegan){
            blocked=![n.userInfo[AVAudioSessionInterruptionWasSuspendedKey] boolValue];
            close_sink(); report("interrupted");
        } else {
            blocked=([n.userInfo[AVAudioSessionInterruptionOptionKey] unsignedIntegerValue]&AVAudioSessionInterruptionOptionShouldResume)==0;
        }
        if(!blocked) enable_audio("interruption-ended");
        else report("resume-deferred");
    }]];
    [observations addObject:[center addObserverForName:AVAudioSessionRouteChangeNotification object:s queue:queue usingBlock:^(NSNotification *n){
        if(observations) report("route-change");
    }]];
    [observations addObject:[center addObserverForName:AVAudioSessionMediaServicesWereResetNotification object:s queue:queue usingBlock:^(NSNotification *n){
        if(observations) { close_sink(); enable_audio("media-reset"); }
    }]];
    enable_audio("guest-start");
}
void ios_audio_end(void){
    if(!observations)return;
    ios_audio_metrics();
    for(id o in observations) [NSNotificationCenter.defaultCenter removeObserver:o];
    observations=nil;
    close_sink();
    AVAudioSession *s=AVAudioSession.sharedInstance;
    if(priorCategory&&priorMode&&ours(s)) {
        NSError *err=nil;
        if(![s setCategory:priorCategory mode:priorMode options:priorOptions error:&err])
            ios_trace("[DSaudio] restore error=%s/%ld",err.domain.UTF8String,(long)err.code);
    }
    priorCategory=nil; priorMode=nil;
}
