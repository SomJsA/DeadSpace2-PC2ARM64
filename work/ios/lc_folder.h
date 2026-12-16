#pragma once
#include <ctype.h>
#include <string.h>
#include <stdint.h>
#include <stdlib.h>
#include <stdio.h>
#include <sys/stat.h>
#include <unistd.h>
#include <fcntl.h>
#include <time.h>

/* Only this game's dedicated sibling inside LC's own Documents. Never walk,
 * enumerate or modify another guest. A stand-alone app has no such suffix. */
static int ds2_lc_root(const char *path, char *out, size_t cap) {
    if (!path || path[0]!='/' || strstr(path,"/../") || strstr(path,"/./")) return 0;
    const char block[]="/Documents/Data/Application/";
    const char *prefix=strstr(path,block);
    if (!prefix) return 0;
    const char *id=prefix+sizeof block-1;
    if(strlen(id)<36 || (strcmp(id+36,"/Documents") && strcmp(id+36,"/Documents/")))return 0;
    for(int k=0;k<36;k++){
        if(k==8||k==13||k==18||k==23) {if(id[k]!='-')return 0;}
        else if(!isxdigit((unsigned char)id[k]))return 0;
    }
    int n=snprintf(out,cap,"%.*s/Documents/DS2",(int)(prefix-path),path);
    return n>0&&(size_t)n<cap;
}
static int ds2_lc_game(const char *root) {
    struct stat st;
    char path[1024];
    if(lstat(root,&st)||!S_ISDIR(st.st_mode))return 0;
    int n=snprintf(path,sizeof path,"%s/game",root);
    return n>0&&(size_t)n<sizeof path&&!lstat(path,&st)&&S_ISDIR(st.st_mode);
}
/* The device owner can request a single launch with a short-lived, ten-digit
 * timestamp next to game. It is never a path, a command line or a URL. */
static int64_t ds2_lc_start(const char *root,int64_t last,int64_t now){
    char path[1024],buf[12]={0};
    int n=snprintf(path,sizeof path,"%s/DS2-I1-LC.start",root);
    if(n<1||(size_t)n>=sizeof path)return 0;
    int file=open(path,O_RDONLY|O_NOFOLLOW|O_NONBLOCK);
    if(file<0)return 0;
    struct stat st;
    int good=!fstat(file,&st)&&S_ISREG(st.st_mode)&&st.st_size==10&&read(file,buf,11)==10;
    close(file);
    if(!good || strspn(buf,"0123456789")!=10)return 0;
    int64_t stamp=strtoll(buf,NULL,10);
    return stamp>last && stamp<=now+15 && stamp>=now-180 ? stamp:0;
}
