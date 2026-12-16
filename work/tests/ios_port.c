#include <stdio.h>
#include <assert.h>
#include <stdlib.h>
#include <unistd.h>
#include "ios_data.h"
#include "ios_motion.h"
#include "pcm_fifo.h"
/* Keep negative fixtures tiny and outside the read-only game tree. */
static void test_broken_dat(void) {
    char dir[]="work/build/ios-r1/invalid-XXXXXX";
    assert(mkdtemp(dir));
    const char *file="DS2DAT0.DAT";
    char dest[256];
    snprintf(dest,sizeof dest,"%s/%s",dir,file);
    unsigned char dat[37]={
        'B','I','G','H',37,0,0,0, 0,0,0,1,0,0,0,36,
        0,0,0,36,0,0,0,1,0,0,0,8
    };
    for(int check=0;check<5;check++){
        if(check==1) dat[23]=2;                 /* last byte out of bounds */
        if(check==2){dat[23]=1;dat[19]=16;}    /* points into header */
        if(check==3){dat[19]=36;dat[8]=255;}   /* invalid entry count */
        if(check==4) dat[8]=0;                  /* valid first file */
        size_t size=check?sizeof dat:16;         /* truncated archive */
        FILE *out=fopen(dest,"wb");assert(out);
        assert(fwrite(dat,1,size,out)==size);
        assert(fclose(out)==0);
        DS2Packs packs;
        const char *err=ds2_check_data(dir,NULL,&packs);
        assert(err&&!strcmp(err,check==4?"DS2DAT1.DAT":file));
    }
    assert(unlink(dest)==0);
    assert(rmdir(dir)==0);
}
int main(int argc,char **argv) {
    assert(argc==4);
    test_broken_dat();
    DS2Packs p;
    const char *err=ds2_check_data(argv[1],NULL,&p);
    if(err){fprintf(stderr,"Failed: %s\n",err); return 1;}
    assert(p.severed&&p.icons&&p.marker&&p.history&&!p.overlay);
    assert(!ds2_check_data(argv[2],NULL,&p)&&!p.severed&&!p.overlay&&!p.marker);
    assert(!ds2_check_data(argv[2],argv[3],&p)&&p.severed&&p.icons&&p.marker&&p.overlay&&p.history);
    assert(ds2_check_data("/missing",NULL,&p)!=NULL);
    assert(ds2_check_data(argv[1],argv[2],&p)!=NULL);
    DS2Motion m=ds2_stick(0,.08,0);assert(!m.y);
    m=ds2_stick(0,.44,0);assert(m.y>9000&&m.y<30000&&!m.sprint);
    m=ds2_stick(0,1,0);assert(m.y==32767&&m.sprint);
    m=ds2_stick(.8,0,m.sprint);assert(m.sprint);
    m=ds2_stick(.6,0,m.sprint);assert(!m.sprint);
    PCMQueue q={0};q.writePos=q.readPos=UINT32_MAX-120;
    int16_t samples[960],dest[960];
    for(int i=0;i<960;i++)samples[i]=i-458;
    for(int i=0;i<17;i++)assert(pcm_put(&q,samples,480));
    assert(!pcm_put(&q,samples,480));
    for(int i=0;i<17;i++)assert(pcm_read(&q,dest,480)==480&&!memcmp(dest,samples,sizeof dest));
    assert(pcm_count(&q)==0&&pcm_read(&q,dest,480)==0);
    for(int i=0;i<960;i++)assert(dest[i]==0);
    assert(pcm_put(&q,samples,220));assert(pcm_read(&q,dest,480)==220);
    assert(!memcmp(dest,samples,220*4)&&dest[440]==0&&dest[959]==0);
    puts("PASS base / merged / overlay / missing and unexpected files / BIGH >2GB, truncated and invalid offsets / Severed descriptor / Marker / motion / PCM roundtrip, overflow, underrun and wrap");
}
