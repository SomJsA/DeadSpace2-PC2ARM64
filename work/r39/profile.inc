/* Shared by both mobile hosts. Set once before boot and immutable while playing. */
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <strings.h>
#include <stdint.h>
#include <unistd.h>
#include <fcntl.h>
#include "r34_schema.h"
#include "ds2_smart_display.h"
static int r34_values[R34_N],r34_w,r34_h,r34_ready;
static char r34_config[4096];
static unsigned r38_hz=60;
int r38_set_adapter(int hz) {
    if(r34_ready||hz<60||hz>240)return 0;
    r38_hz=(unsigned)hz;
    return 1;
}
unsigned r38_adapter_hz(void){return r38_hz;}
int r38_vsync(void){return r34_ready?r34_values[R34_vsync]:1;}
static int r34_valid(int index,int v) {
    for(int i=0;r34_choices[index][i]>=0;i++) if(r34_choices[index][i]==v)return 1;
    return 0;
}
int r34_apply(const int *values,int n) {
    if(n!=R34_N||!values||r34_ready)return 0;
    for(int i=0;i<n;i++)if(!r34_valid(i,values[i]))return 0;
    memcpy(r34_values,values,sizeof r34_values);
    return 1;
}
int r34_get(int i){return i>=0&&i<R34_N?r34_values[i]:0;}
#include "scale.inc"
int r34_start(int sw,int sh){
    int shortEdge=r34_values[R34_resolution];
    ds2_display_plan plan=ds2_display(sw,sh,shortEdge,1,1);
    if(shortEdge==0 && sw>=sh && sh>=480 && sw<=8192){plan.w=sw;plan.h=sh;}
    r34_w=plan.w;r34_h=plan.h;
    r36_select();
    size_t at=0;
#define ADD(...) do{int k=snprintf(r34_config+at,sizeof(r34_config)-at,__VA_ARGS__); if(k<0||(size_t)k>=sizeof(r34_config)-at)return 0;at+=(size_t)k;}while(0)
    ADD("Window.Width = %d\r\nWindow.Height = %d\r\nWindow.Hz = %u\r\nWindow.VSync = %s\r\nWindow.Fullscreen = true\r\n",r34_w,r34_h,r38_hz,r34_get(R34_vsync)?"true":"false");
    ADD("QualityOptions.ConfigType = 1\r\n");
    for(const struct r34_setting *p=r34_keys;p->key;p++){
        int v=r34_values[p->pos];
        if(!p->kind) ADD("%s = %s\r\n",p->key,v?"true":"false");
        else if(p->kind==2) ADD("%s = %d.%02d000000\r\n",p->key,v/100,v%100);
        else ADD("%s = %d\r\n",p->key,v);
    }
#undef ADD
    char str[20];
    snprintf(str,sizeof str,"%d",r34_w); if(setenv("VOID_RENDER_WIDTH",str,1))return 0;
    snprintf(str,sizeof str,"%d",r34_h); if(setenv("VOID_RENDER_HEIGHT",str,1))return 0;
    snprintf(str,sizeof str,"%d",r34_values[R34_fps]); if(setenv("VOID_FPS_LIMIT",str,1))return 0;
    r34_ready=1;
    void_log("[r38] adapter=%u cap=%d vsync=%d match=%d budgetUs=%d",r38_hz,r34_get(R34_fps),
             r38_vsync(),r34_get(R34_autoRefresh),1000000/r34_get(R34_fps));
    void_log("[launch34] surface=%dx%d render=%dx%d fps=%d fxaa=%d AF=%d skip=%d history=%d invert=%d mode=%d opacity=%d swipe=%d",
        sw,sh,r34_w,r34_h,r34_get(R34_fps),r34_get(R34_fxaa),r34_get(R34_af),r34_get(R34_skip),r34_get(R34_history),
        r34_get(R34_abxy),r34_get(R34_mode),r34_get(R34_opacity),r34_get(R34_sensitivity));
    void_log("[launch34] quality=%d,%d subs=%d music=%d sfx=%d voice=%d mask=%d%d%d%d%d%d%d%d%d%d%d",
       r34_get(R34_ShaderQuality),r34_get(R34_Shadows),r34_get(R34_subtitles),r34_get(R34_MusicVol),r34_get(R34_SFXVol),r34_get(R34_VoiceVol),
       r34_get(R34_Bloom),r34_get(R34_Glow),r34_get(R34_DoF),r34_get(R34_fxaa),r34_get(R34_Blur),r34_get(R34_ManipColor),r34_get(R34_ActorMotionBlur),r34_get(R34_Flare),r34_get(R34_Distortion),r34_get(R34_HighLightQuality),r34_get(R34_Decals));
    return 1;
}
unsigned ds2_game_dimension(unsigned fallback,int vertical){
    return !r34_ready?fallback:(unsigned)(vertical?r34_h:r34_w);
}
double r34_interval(double count,double ms) {
    /* The normal limiter multiplies its target by two. Normalize that call
     * once, independently of display Hz. Leave clock scaling and other calls alone. */
    if(r34_ready && count==2 && ms>0 && ms<40){
        static int reported;
        double target=1000.0/(double)r34_get(R34_fps);
        if(!__atomic_exchange_n(&reported,1,__ATOMIC_RELAXED))
            void_log("[r38] game limiter count=2 base=%.4f target=%.4f ms",ms,target);
        return target;
    }
    return count*ms;
}
unsigned r34_fxaa_enabled(void){return (unsigned)r34_get(R34_fxaa);}
void r34_lock_quality(unsigned char *dst){
    if(!r34_ready)return;
    for(int i=0;i<11;i++)dst[i]=(unsigned char)r34_values[r34_quality[i]];
    for(int i=11;i<13;i++)memcpy(dst+12+4*(i-11),r34_values+r34_quality[i],4);
}
uint32_t r34_locked(const char *key,uint32_t old){
    if(!r34_ready||!key||!*key)return old;
    if(!strcasecmp(key,"Window.Width"))return r34_w;
    if(!strcasecmp(key,"Window.Height"))return r34_h;
    if(!strcasecmp(key,"Window.Hz"))return r38_hz;
    if(!strcasecmp(key,"Window.VSync"))return (uint32_t)r38_vsync();
    if(!strcasecmp(key,"Window.Fullscreen")||!strcasecmp(key,"QualityOptions.ConfigType"))return 1;
    for(const struct r34_setting *p=r34_keys;p->key;p++)if(!strcasecmp(key,p->key)){
        int v=r34_values[p->pos];
        if(p->kind==2){uint32_t u;float a=v*.01f;memcpy(&u,&a,4);return u;}
        return v;
    }
    return old;
}
/* Windows CreateFile on the one config file returns a fresh anonymous descriptor.
 * The original PC settings and all save paths stay outside this mapping. */
int r34_is_profile(const char *root,const char *host){
    if(!r34_ready||!root||!host)return 0;
    size_t len=strlen(root);
    return !strncmp(root,host,len)&&!strcasecmp(host+len,"/AppData/Local/EA Games/Dead Space 2/settings.txt");
}
int r34_profile_fd(const char *root,int truncate){
    char path[1200];
    int len=snprintf(path,sizeof path,"%s/Temp/launcher-XXXXXX",root);
    if(len<=0||len>=(int)sizeof path)return -1;
    int fd=mkstemp(path);
    if(fd<0)return -1;
    if(unlink(path)){close(fd);return -1;}
    fcntl(fd,F_SETFD,FD_CLOEXEC);
    if(!truncate){
        size_t n=strlen(r34_config);
        if(write(fd,r34_config,n)!=(ssize_t)n||lseek(fd,0,SEEK_SET)<0){close(fd);return -1;}
    }
    void_log("[launch34] settings.txt %s",truncate?"session-only write":"launcher snapshot");
    return fd;
}
