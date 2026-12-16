/* Compile against the generated host headers. No game data or devices required.
 * Run from the project root using a fresh process for each boot geometry. */
#include <assert.h>
#include <math.h>
#include <sys/stat.h>
#define void_log(...) ((void)0)
#include "r34_profile.inc"

static void check_files(void) {
    const char root[]="work/build/r34/profile-test";
    assert(r34_is_profile(root,"work/build/r34/profile-test/AppData/Local/EA Games/Dead Space 2/SETTINGS.txt"));
    assert(!r34_is_profile(root,"work/build/r34/profile-test/Documents/EA Games/Dead Space 2/ds_slot_01.deadspace2saved"));
    assert(!r34_is_profile(root,"work/build/r34/profile-test/AppData/Local/EA Games/Dead Space 2/settings.txt.bak"));
    int rd=r34_profile_fd(root,0), wr=r34_profile_fd(root,1);
    struct stat st;
    assert(rd>=0 && wr>=0 && rd!=wr);
    assert(fstat(wr,&st)==0 && st.st_size==0 && st.st_nlink==0);
    assert(write(wr,"QualityOptions.EdgeAA = true",28)==28);
    assert(close(wr)==0);
    for(int pass=0;pass<2;pass++) {
        char buf[4096]={0};
        if(pass) rd=r34_profile_fd(root,0);
        assert(rd>=0 && fstat(rd,&st)==0 && st.st_nlink==0);
        assert(read(rd,buf,sizeof buf-1)==(ssize_t)strlen(r34_config));
        assert(!strcmp(buf,r34_config));
        assert(strstr(buf,"Audio.MusicVol = 0.40000000\r\n"));
        assert(strstr(buf,"QualityOptions.EdgeAA = false\r\n"));
        assert(close(rd)==0);
    }
}

int main(int argc, char **argv) {
    assert(argc==7 && R34_N==29);
    int sw=atoi(argv[1]),sh=atoi(argv[2]),cap=atoi(argv[3]),fps=atoi(argv[4]);
    int w=atoi(argv[5]),h=atoi(argv[6]);
    int values[R34_N], choices=0;
    assert(r34_apply(r34_default,R34_N));
    assert(!r34_apply(NULL,R34_N) && !r34_apply(r34_default,R34_N-1));
    assert(ds2_game_dimension(123,0)==123 && r34_locked("Window.Width",99)==99);
    assert(r34_get(R34_mode)==0 && r34_get(R34_resolution)==720 && r34_get(R34_fps)==30 && r34_fxaa_enabled());
    for(int i=0;i<R34_N;i++) {
        memcpy(values,r34_default,sizeof values);
        for(int j=0;r34_choices[i][j]>=0;j++) {
            values[i]=r34_choices[i][j];
            assert(r34_apply(values,R34_N) && r34_get(i)==values[i]);
            choices++;
        }
        values[i]=-1;
        assert(!r34_apply(values,R34_N));
        values[i]=999;
        assert(!r34_apply(values,R34_N));
    }
    memcpy(values,r34_default,sizeof values);
    values[R34_resolution]=cap;
    values[R34_fps]=fps;
    values[R34_fxaa]=0;
    values[R34_Shadows]=0;
    values[R34_MusicVol]=40;
    values[R34_subtitles]=0;
    assert(r34_apply(values,R34_N) && r34_start(sw,sh));
    assert(!r34_apply(r34_default,R34_N));
    assert((int)ds2_game_dimension(0,0)==w && (int)ds2_game_dimension(0,1)==h);
    assert(atoi(getenv("VOID_RENDER_WIDTH"))==w && atoi(getenv("VOID_RENDER_HEIGHT"))==h);
    assert(atoi(getenv("VOID_FPS_LIMIT"))==fps && !r34_fxaa_enabled());
    assert(fabs(r34_interval(2,1000./60)-1000./fps)<1e-7);
    assert(r34_interval(3,16.5)==49.5 && r34_interval(2,12)==24);
    assert(r34_locked("qualityoptions.edgeaa",1)==0 && r34_locked("Audio.Subtitles",1)==0);
    assert(r34_locked("Window.Width",3)==(unsigned)w && r34_locked("Window.Height",3)==(unsigned)h);
    assert(r34_locked("Window.Hz",30)==60 && r34_locked("other",42)==42);
    for(const struct r34_setting *k=r34_keys;k->key;k++) {
        uint32_t n=r34_locked(k->key,999);
        if(k->kind==2) {
            float f;
            memcpy(&f,&n,4);
            assert(fabs(f-values[k->pos]/100.)<1e-6);
        } else assert(n==(unsigned)values[k->pos]);
    }
    unsigned char mask[21];
    memset(mask,0xff,sizeof mask);
    r34_lock_quality(mask);
    for(int i=0;i<11;i++)assert(mask[i]==values[r34_quality[i]]);
    int shader,shadow;
    memcpy(&shader,mask+12,4);memcpy(&shadow,mask+16,4);
    assert(mask[3]==0 && mask[11]==255 && mask[20]==255 && shader==1 && shadow==0);
    check_files();
    printf("PASS %dx%d cap=%d -> %dx%d fps=%d keys=%d choices=%d bad=%d quality=13 snapshot=isolated\n",
        sw,sh,cap,w,h,fps,R34_N,choices,2*R34_N);
    return 0;
}
