#define _FILE_OFFSET_BITS 64
#include "ios_data.h"
#include <stdio.h>
#include <sys/stat.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <ctype.h>
#include <dirent.h>

static uint32_t big32(const uint8_t *p){
    return (uint32_t)p[0]<<24|(uint32_t)p[1]<<16|(uint32_t)p[2]<<8|p[3];
}
static char *trim(char *s){
    while(*s&&isspace((unsigned char)*s)) s++;
    char *end=s+strlen(s);
    while(end>s&&isspace((unsigned char)end[-1])) *--end=0;
    return s;
}
static int archive(FILE *f,uint64_t size,int dlc){
    uint8_t hdr[16],row[12*512];
    if(size<36||size>UINT32_MAX||fread(hdr,1,16,f)!=16||memcmp(hdr,"BIGH",4)) return 0;
    uint32_t length; memcpy(&length,hdr+4,4);
    uint32_t n=big32(hdr+8),end=big32(hdr+12);
    if(length!=size||!n||n>1000000||end!=24+12*n||end>size)return 0;
    uint32_t stream=0,lvl=0,len=0;
    while(n){
        uint32_t batch=n>512?512:n;
        if(fread(row,12,batch,f)!=batch) return 0;
        for(uint32_t i=0;i<batch;i++){
            const uint8_t *p=row+12*i;
            uint32_t off=big32(p),bytes=big32(p+4),key=big32(p+8);
            if(off<end || !bytes || (uint64_t)off+bytes>size)return 0;
            if(key==0x4f21d71f && bytes>=16) stream=off;
            if(key==0x73650f2a && bytes<=4096) {lvl=off;len=bytes;}
        }
        n-=batch;
    }
    if(!dlc)return 1;
    char desc[4097];
    if(!stream||!lvl||fseeko(f,stream,SEEK_SET)||fread(hdr,1,4,f)!=4||memcmp(hdr,"3slo",4)
        ||fseeko(f,lvl,SEEK_SET)||fread(desc,1,len,f)!=len) return 0;
    desc[len]=0;
    static const char *expected[]={"3",NULL,NULL,"0","0","pdlc1_ch01_mng","pdlc1_ch01_mng.str","XONTREALPR_CB22182_E50854D_v3"};
    char *save=NULL;
    int at=0;
    for(char *s=strtok_r(desc,"\n",&save);s&&at<8;s=strtok_r(NULL,"\n",&save)){
        char *c=strstr(s,"//");if(c)*c=0;
        s=trim(s);
        if(!*s)continue;
        if(expected[at]&&strcmp(s,expected[at])) return 0;
        at++;
    }
    return at==8;
}
static int marker(FILE *f,uint64_t size,DS2Packs *p){
    if(!size||size>65536) return 0;
    char *buf=calloc(1,size+1);
    if(!buf)return 0;
    if(fread(buf,1,size,f)!=size){free(buf);return 0;}
    char section[64]="",*save=NULL;
    for(char *s=strtok_r(buf,"\n",&save);s;s=strtok_r(NULL,"\n",&save)){
        if(!strncmp(s,"\xef\xbb\xbf",3))s+=3;
        s[strcspn(s,";#")]=0;
        s=trim(s);
        if(*s=='[' && s[strlen(s)-1]==']'){
            s[strlen(s)-1]=0;snprintf(section,sizeof section,"%s",trim(s+1));continue;
        }
        char *v=strchr(s,'=');
        if(!v)continue;
        *v++=0;s=trim(s);v=trim(v);
        int yes=!strcmp(v,"1");
        if(!strcasecmp(section,"graphics")&&!strcasecmp(s,"MaxAnisotropy")&&*v&&strlen(v)<=2&&strspn(v,"0123456789")==strlen(v)){
            p->anisotropy=atoi(v)>16?16:atoi(v);
        }
        if(!strcasecmp(section,"input")&&!strcasecmp(s,"InvertABXYButtons"))p->invert=yes;
        if(!strcasecmp(section,"general")&&!strcasecmp(s,"SkipIntro"))p->skip=yes;
        if(!strcasecmp(section,"fixes")&&!strcasecmp(s,"FixInputHistory"))p->history=yes;
    }
    free(buf);p->marker=1;return 1;
}
static int regular(const char *base,const char *name,char *path,struct stat *st){
    if(!base||snprintf(path,1024,"%s/%s",base,name)>=1024) return 0;
    return lstat(path,st)==0 && S_ISREG(st->st_mode);
}
const char *ds2_check_data(const char *game,const char *extra,DS2Packs *p){
    static const char *names[]={"DS2DAT0.DAT","DS2DAT1.DAT","DS2DAT6.DAT","DS2DAT7.DAT","DS2DAT8.DAT","DS2DAT9.DAT",
        "DS2DAT2.DAT","DS2DAT3.DAT","MarkerPatch.ini","movies/en/vt_01_01.vp6"};
    *p=(DS2Packs){0};
    if(extra){
        DIR *d=opendir(extra);
        if(d){
            struct dirent *entry;
            int ok=1;
            while((entry=readdir(d))){
                const char *n=entry->d_name;
                if(!strcmp(n,".")||!strcmp(n,"..")||!strcmp(n,".DS_Store"))continue;
                struct stat st;char path[1024];
                if((strcmp(n,names[0])&&strcmp(n,names[6])&&strcmp(n,names[7])&&strcmp(n,names[8]))||!regular(extra,n,path,&st)){
                    ok=0;break;
                }
                p->overlay=1;
            }
            closedir(d);
            if(!ok)return "Addons";
        }
    }
    for(int i=0;i<10;i++){
        const char *name=names[i];char path[1024];struct stat st;
        if(!(p->overlay && regular(extra,name,path,&st)) && !regular(game,name,path,&st)){
            if(i>=6&&i<=8)continue;
            return name;
        }
        if(st.st_size<=0)return name;
        FILE *f=fopen(path,"rb");
        if(!f)return name;
        int ok=i==9 ? fgetc(f)!=EOF : i==8 ? marker(f,st.st_size,p) : archive(f,st.st_size,i==6);
        fclose(f);
        if(!ok)return name;
        if(i==6)p->severed=1;
        if(i==7)p->icons=1;
    }
    return NULL;
}
