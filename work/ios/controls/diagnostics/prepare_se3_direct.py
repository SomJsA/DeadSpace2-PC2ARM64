"""Stage the USB-driven SE 3 probe against the verified I16 sources."""

import hashlib
import json
from pathlib import Path
import plistlib
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


BUILD = Path(__file__).resolve().parents[4] / "work/build/ios-touch"
IDENTIFIER = "com.somjs.ds2.ios.se3diagnostic"
OUT = BUILD / "i16/se3-probe/i16-se3-diagnostics.zip"
KEY_OUT = OUT.with_name("i16-se3-diagnostics-keys.zip")


def replace(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"Expected a single I16 source anchor for {old!r}")
    return source.replace(old, new)


DECLARATIONS = r'''
extern void d3d_request_frame_dump(void);
extern BOOL ds2_se3_audio_begin(void);
extern BOOL ds2_se3_audio_export(NSURL *,NSString *);
extern void ds2_se3_audio_cancel(void);
'''

MEMBERS = r'''
    NSString *_se3Session;
    NSTimer *_se3Timer;
    NSInteger _se3Sequence;
    CFTimeInterval _se3Deadline,_se3NextFrame,_se3LastFrame,_se3PulseEnd;
    unsigned _se3Frames,_se3FrameBudget;
    BOOL _se3Audio;
'''

LAUNCHER = r'''
-(void)se3StopActions {
    if(!_se3Session)return;
    if(_se3PulseEnd)ds2_physical(0,0,0,0,0,0,0,0);
    if(_se3Audio)ds2_se3_audio_cancel();
    _se3PulseEnd=0;_se3Frames=0;_se3Audio=NO;
}
-(void)se3Tick {
    CFTimeInterval now=CACurrentMediaTime();
    if(now>=_se3Deadline){
        [_se3Timer invalidate];_se3Timer=nil;
        [self se3StopActions];
        ios_trace("[se3-diag] watchdog");
        if(_playing)[self didFinish:0];
        return;
    }
    if(!_active || _ended)return;
    if(_se3PulseEnd && now>=_se3PulseEnd){
        ds2_physical(0,0,0,0,0,0,0,0);
        _se3PulseEnd=0;
    }
    if(_se3Audio && ds2_se3_audio_export(_data,_se3Session)){
        _se3Audio=NO;
        ios_audio_metrics();
    }
    if(_se3Frames && now>=_se3NextFrame){
        d3d_request_frame_dump();
        _se3Frames--;_se3LastFrame=now;_se3NextFrame=now+.50;
        ios_trace("[se3-diag] frame seq=%ld remaining=%u uptime=%.3f epoch=%.3f",
                  (long)_se3Sequence,_se3Frames,now,NSDate.date.timeIntervalSince1970);
    }
    NSURL *file=[_data URLByAppendingPathComponent:@"se3-diagnostic.json"];
    NSNumber *bytes=nil;
    if(![file getResourceValue:&bytes forKey:NSURLFileSizeKey error:nil] || bytes.unsignedIntegerValue>512)return;
    NSData *payload=[NSData dataWithContentsOfURL:file];
    if(!payload.length || payload.length>512)return;
    id request=[NSJSONSerialization JSONObjectWithData:payload options:0 error:nil];
    if(![request isKindOfClass:NSDictionary.class] || ![request[@"session"] isEqual:_se3Session] ||
       ![request[@"seq"] isKindOfClass:NSNumber.class] || ![request[@"action"] isKindOfClass:NSString.class])return;
    NSInteger seq=[request[@"seq"] integerValue];
    if(seq<=_se3Sequence || seq>10000)return;
    _se3Sequence=seq;
    NSString *action=request[@"action"];
    unsigned bit=0;
    const char *result="unavailable";
    if([action isEqual:@"start"] && !_playing && !_checking && _play.enabled && !self.presentedViewController){
        [self start];result="accepted";
    }else if([action isEqual:@"end"] && _playing){
        result="accepted";
        ios_trace("[se3-diag] request seq=%ld action=end %s",(long)seq,result);
        [self didFinish:0];return;
    }else if(_playing && !_loading && !_se3Audio && !_se3Frames && !_se3PulseEnd){
        NSDictionary *menu=@{@"a":@4096,@"b":@8192,@"up":@1,@"down":@2,@"left":@4,@"right":@8};
        bit=[menu[action] unsignedIntValue];
        if(bit){
            int accepted=ds2_physical(1,bit,0,0,0,0,0,0);
            _se3PulseEnd=now+.20;
            result=accepted?"accepted":"input-rejected";
        }else if([action isEqual:@"frame"] || [action isEqual:@"series"]){
            unsigned count=[action isEqual:@"series"]?16:1;
            if(count<=_se3FrameBudget){
                _se3FrameBudget-=count;_se3Frames=count;_se3NextFrame=now;
                result="accepted";
            }
        }else if([action isEqual:@"audio"] && now-_se3LastFrame>=1.5 && ds2_se3_audio_begin()){
            _se3Audio=YES;result="accepted";
        }
    }
    ios_trace("[se3-diag] request seq=%ld action=%.24s %s uptime=%.3f epoch=%.3f",
              (long)seq,action.UTF8String,result,now,NSDate.date.timeIntervalSince1970);
}
-(void)se3Prepare {
    if(![NSBundle.mainBundle.bundleIdentifier isEqual:@"com.somjs.ds2.ios.se3diagnostic"])return;
    NSString *session=NSProcessInfo.processInfo.environment[@"DS2_SE3_DIAGNOSTIC"];
    NSCharacterSet *allowed=[NSCharacterSet characterSetWithCharactersInString:
        @"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-"];
    if(session.length<8 || session.length>50 || [session rangeOfCharacterFromSet:allowed.invertedSet].location!=NSNotFound)return;
    _se3Session=[session copy];_se3FrameBudget=60;_se3Deadline=CACurrentMediaTime()+480;
    NSUserDefaults *prefs=NSUserDefaults.standardUserDefaults;
    NSMutableDictionary *settings=[[prefs dictionaryForKey:@"DS2.Launcher.34"] mutableCopy]?:[NSMutableDictionary dictionary];
    settings[@"resolution"]=@0;settings[@"fxaa"]=@0;
    [prefs setObject:settings forKey:@"DS2.Launcher.34"];
    _hint.text=DS2Summary();
    __weak DS2Launcher *weakSelf=self;
    _se3Timer=[NSTimer scheduledTimerWithTimeInterval:.20 repeats:YES block:^(NSTimer *timer){
        DS2Launcher *launcher=weakSelf;
        if(launcher)[launcher se3Tick];else [timer invalidate];
    }];
    ios_trace("[se3-diag] ready session=%s native=1 fxaa=0 epoch=%.3f",session.UTF8String,NSDate.date.timeIntervalSince1970);
}
'''

AUDIO = r'''
/* The direct test copies only the game's own output buffers. It never opens an audio input. */
enum { SE3AudioBlocks=2400, SE3AudioFrames=480 };
enum { SE3AudioIdle, SE3AudioRecording, SE3AudioReady, SE3AudioDone };
static _Atomic unsigned se3_audio_state;
static unsigned se3_audio_block;
static int16_t se3_audio_pcm[SE3AudioBlocks][SE3AudioFrames*2];
static struct { uint64_t ns; uint32_t got; int32_t error; } se3_audio_marks[SE3AudioBlocks];

BOOL ds2_se3_audio_begin(void) {
    unsigned state=SE3AudioIdle;
    return output && atomic_compare_exchange_strong(&se3_audio_state,&state,SE3AudioRecording);
}
void ds2_se3_audio_cancel(void) {
    unsigned state=SE3AudioRecording;
    atomic_compare_exchange_strong(&se3_audio_state,&state,SE3AudioDone);
}
static unsigned se3_copy_buffer(const int16_t *samples,uint32_t got) {
    if(atomic_load_explicit(&se3_audio_state,memory_order_acquire)!=SE3AudioRecording)return SE3AudioBlocks;
    unsigned block=se3_audio_block;
    if(block>=SE3AudioBlocks)return SE3AudioBlocks;
    struct timespec stamp={0};
    clock_gettime(CLOCK_MONOTONIC,&stamp);
    se3_audio_marks[block].ns=(uint64_t)stamp.tv_sec*1000000000ull+(uint64_t)stamp.tv_nsec;
    se3_audio_marks[block].got=got;
    memcpy(se3_audio_pcm[block],samples,sizeof se3_audio_pcm[block]);
    return block;
}
static void se3_finish_buffer(unsigned block,OSStatus error) {
    if(block>=SE3AudioBlocks)return;
    se3_audio_marks[block].error=error;
    if(++se3_audio_block==SE3AudioBlocks){
        unsigned state=SE3AudioRecording;
        atomic_compare_exchange_strong(&se3_audio_state,&state,SE3AudioReady);
    }
}
BOOL ds2_se3_audio_export(NSURL *directory,NSString *session) {
    unsigned state=SE3AudioReady;
    if(!atomic_compare_exchange_strong(&se3_audio_state,&state,SE3AudioDone))return NO;
    dispatch_async(dispatch_get_global_queue(QOS_CLASS_UTILITY,0),^{
        NSString *base=[@"se3-audio-" stringByAppendingString:session];
        NSURL *pcm=[directory URLByAppendingPathComponent:[base stringByAppendingString:@".s16le"]];
        NSURL *marks=[directory URLByAppendingPathComponent:[base stringByAppendingString:@".csv"]];
        NSData *data=[NSData dataWithBytesNoCopy:se3_audio_pcm length:sizeof se3_audio_pcm freeWhenDone:NO];
        NSMutableString *table=[NSMutableString stringWithString:@"buffer,monotonic_ns,source_frames,enqueue_status\n"];
        for(unsigned i=0;i<SE3AudioBlocks;i++){
            [table appendFormat:@"%u,%llu,%u,%d\n",i,(unsigned long long)se3_audio_marks[i].ns,
                se3_audio_marks[i].got,se3_audio_marks[i].error];
        }
        NSError *pcmError=nil,*marksError=nil;
        BOOL wrote=[data writeToURL:pcm options:NSDataWritingAtomic error:&pcmError];
        BOOL wroteMarks=[table writeToURL:marks atomically:YES encoding:NSUTF8StringEncoding error:&marksError];
        ios_trace("[se3-diag] audio pcm=%d marks=%d rate=48000 channels=2 blocks=%u bytes=%zu error=%ld/%ld",
                  wrote,wroteMarks,SE3AudioBlocks,sizeof se3_audio_pcm,(long)pcmError.code,(long)marksError.code);
    });
    return YES;
}
'''


def app_source(source):
    for old, new in (
        ('extern void ios_display_set_thermal_limit(unsigned fps);',
         'extern void ios_display_set_thermal_limit(unsigned fps);\n'+DECLARATIONS),
        ('    NSTimer *_metrics;', '    NSTimer *_metrics;\n'+MEMBERS),
        ('    ios_trace("[ios] DS2 I16 launch %lld arm64 AOT",(long long)time(NULL));',
         '    ios_trace("[ios] DS2 I16 launch %lld arm64 AOT",(long long)time(NULL));\n    [self se3Prepare];'),
        ('-(void)firstFrame {[_loading removeFromSuperview];_loading=nil;}',
         LAUNCHER+'\n-(void)firstFrame {[_loading removeFromSuperview];_loading=nil;}'),
        ('    _active=NO;\n    if(_playing){','    _active=NO;\n    [self se3StopActions];\n    if(_playing){'),
        ('    _ended=YES;_playing=NO;',
         '    [self se3StopActions];[_se3Timer invalidate];_se3Timer=nil;\n    _ended=YES;_playing=NO;'),
    ):
        source=replace(source,old,new)
    return source


def audio_source(source):
    source=replace(source,'static AudioQueueRef output;',
                   '#include <time.h>\nstatic AudioQueueRef output;\n'+AUDIO)
    anchor='    OSStatus e=AudioQueueEnqueueBuffer(q,buf,0,NULL);'
    return replace(source,anchor,
                   '    unsigned block=se3_copy_buffer(pcm,got);\n'+anchor+'\n    se3_finish_buffer(block,e);')


def direct_info(data):
    info=plistlib.loads(data)
    assert info["CFBundleIdentifier"]=="com.somjs.ds2.ios.lc" and info["CFBundleVersion"]=="19"
    info["CFBundleIdentifier"]=IDENTIFIER
    info["CFBundleDisplayName"]="DS2 SE3 Test"
    info["DS2LCSharedData"]=False
    assert info["UIFileSharingEnabled"] and info["CFBundleShortVersionString"]=="0.2.37"
    return plistlib.dumps(info,sort_keys=False)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def keyboard_stage():
    name="ios/ios_main.m"
    with ZipFile(OUT) as package:
        before=package.read(name)
        assert json.loads(package.read("manifest.json"))[name]["after"]==digest(before)
    source=before.decode()
    for old,new in (
        ('extern void d3d_request_frame_dump(void);',
         'extern void d3d_request_frame_dump(void);\nextern void void_input_key(uint32_t,int);'),
        ('    unsigned _se3Frames,_se3FrameBudget;', '    unsigned _se3Frames,_se3FrameBudget,_se3GuestKey;'),
        ('''-(void)se3StopActions {
    if(!_se3Session)return;
    if(_se3PulseEnd)ds2_physical(0,0,0,0,0,0,0,0);''', '''-(void)se3ReleaseInput {
    if(!_se3PulseEnd)return;
    if(_se3GuestKey){
        void_input_key(_se3GuestKey,0);_se3GuestKey=0;
    }else ds2_physical(0,0,0,0,0,0,0,0);
    _se3PulseEnd=0;
}
-(void)se3StopActions {
    if(!_se3Session)return;
    [self se3ReleaseInput];'''),
        ('''    if(_se3PulseEnd && now>=_se3PulseEnd){
        ds2_physical(0,0,0,0,0,0,0,0);
        _se3PulseEnd=0;
    }''', '    if(now>=_se3PulseEnd)[self se3ReleaseInput];'),
        ('''        bit=[menu[action] unsignedIntValue];
        if(bit){''', '''        NSDictionary *keyboard=@{@"enter":@13,@"space":@32,@"escape":@27,@"key-up":@38,
            @"key-down":@40,@"key-left":@37,@"key-right":@39};
        bit=[menu[action] unsignedIntValue];
        unsigned key=[keyboard[action] unsignedIntValue];
        if(key){
            _se3GuestKey=key;_se3PulseEnd=now+.20;
            void_input_key(key,1);result="accepted-key";
        }else if(bit){'''),
        ('ready session=%s native=1 fxaa=0 epoch=', 'ready session=%s native=1 fxaa=0 keyboard=1 epoch='),
    ):
        source=replace(source,old,new)
    after=source.encode()
    write_zip(KEY_OUT,{name:after},{name:{"before":digest(before),"after":digest(after)}})


def write_zip(path,output,manifest):
    path.parent.mkdir(parents=True,exist_ok=True)
    with ZipFile(path,"w") as package:
        for name,data in {"manifest.json":(json.dumps(manifest,indent=2)+"\n").encode(),**output}.items():
            package.writestr(ZipInfo(name),data,ZIP_DEFLATED)
    print(path,digest(path.read_bytes()))


def stage():
    output={}
    manifest={}
    patches=(
        ("i16/i16-input-context.zip","ios/ios_main.m",lambda data: app_source(data.decode()).encode()),
        ("i16/i16-input-context.zip","ios/Info.plist",direct_info),
        ("i15/i15-flare-audio.zip","ios/ios_audio.m",lambda data: audio_source(data.decode()).encode()),
    )
    for path,name,edit in patches:
        with ZipFile(BUILD/path) as package:
            before=package.read(name)
            assert json.loads(package.read("manifest.json"))[name]["after"]==digest(before)
            after=edit(before)
        output[name]=after
        manifest[name]={"before":digest(before),"after":digest(after)}
    write_zip(OUT,output,manifest)


if __name__=="__main__":
    if sys.argv[1:]==["--keys"]:
        keyboard_stage()
    else:
        stage()
