#pragma once
#include <stdbool.h>
#include <stdint.h>
#include <math.h>

enum { DS2TouchWords=220, DS2ListPage=4, DS2TreePage=11, DS2ShopPage=8, DS2ChooserPage=51 };
enum { DS2Up=1, DS2Down=2, DS2Left=4, DS2Right=8, DS2Start=16, DS2Back=32, DS2Takeoff=64,
       DS2Locator=128, DS2LB=256, DS2RB=512, DS2A=4096, DS2B=8192, DS2X=16384, DS2Y=32768 };

static inline int ds2_touch_panel(const int32_t *s) {
    if (!s[0] || (s[1]&0x40000000)) return -1;
    if (s[4]>=1 && s[4]<=3) return s[4];
    return (s[1]&0x200000) ? 1 : 0;
}

static inline int ds2_touch_page(const int32_t *s) {
    if(s[39]!=1)return 0;
    if(s[4]==2&&s[33]>=0&&s[33]<s[34]&&s[34]<=30){
        if(s[32]==DS2ListPage&&s[34]<=6)return DS2ListPage;
        if(s[32]==DS2TreePage&&s[35]>0&&s[35]<=s[36]&&s[36]<=30)return DS2TreePage;
    }
    if(s[4]!=3||s[33]<0||s[33]>2)return 0;
    if(s[32]==DS2ChooserPage)return DS2ChooserPage;
    if(s[32]!=DS2ShopPage||s[37]!=6||s[38]!=3||s[34]<0||s[34]>1365||
       s[35]<0||s[35]>=3||s[36]<0||s[36]>=6||s[40]<=0||s[40]>8192)return 0;
    return (s[34]+s[35])*6+s[36]+1<=s[40] ? DS2ShopPage : 0;
}

static inline int ds2_touch_focus(const int32_t *s,int page) {
    if(page==DS2TreePage)return s[35];
    if(page==DS2ListPage||page==DS2ChooserPage)return s[33]+1;
    if(page==DS2ShopPage)return (s[34]+s[35])*6+s[36]+1;
    return 0;
}

static inline int ds2_touch_station_hit(const int32_t *s,float x,float y,float w,float h) {
    if(w<=0||h<=0||x<0||x>w||y<0||y>h)return 0;
    float u=(x-w*.5f)/h,v=y/h;
    switch(ds2_touch_page(s)){
        case DS2ListPage:{
            int row=(int)lroundf((v-.224f)/.0596f);
            return u>=-.319f && u<=.496f && row>=0 && row<s[34] &&
                fabsf(v-(.224f+row*.0596f))<=.0297f ? row+1 : 0;
        }
        case DS2TreePage:{
            int target=0;float best=1;
            for(int i=1;i<=s[36];i++){
                int n=40+6*(i-1),col=s[n],row=s[n+1];
                if(col<0||col>9||row<0||row>6)continue;
                float dx=(u-(-.271f+.091f*col))/.044f;
                float dy=(v-(.530f-.0638f*row))/.0318f;
                float distance=dx*dx+dy*dy;
                if(distance<best){best=distance;target=i;}
            }
            return target;
        }
        case DS2ChooserPage:{
            int col=(int)lroundf((u+.045f)/.219f);
            return col>=0 && col<=2 && fabsf(v-.410f)<=.098f &&
                fabsf(u+.045f-.219f*col)<=.097f ? col+1 : 0;
        }
        case DS2ShopPage:{
            int target=0;float best=1;
            for(int row=0;row<3;row++)for(int col=0;col<6;col++){
                int order=(row+s[34])*6+col+1;
                if(order>s[40])continue;
                float cx=-.096f+.1034f*col+.0019f*col*col-.0056f*row;
                float cy=.300f+.102f*row+.0009f*row*col;
                float distance=fmaxf(fabsf((u-cx)/.052f),fabsf((v-cy)/.051f));
                if(distance<best){best=distance;target=order;}
            }
            return target;
        }
        default:return 0;
    }
}

static inline unsigned ds2_touch_focus_edge(const int32_t *s,int page,int goal,int top){
    int focus=ds2_touch_focus(s,page);
    if(focus<1||(focus==goal&&(page!=DS2ShopPage||s[34]==top)))return 0;
    if(page==DS2ListPage)return goal<focus?DS2Up:DS2Down;
    if(page==DS2TreePage && focus<=s[36]){
        int n=40+6*(focus-1);
        for(int dir=0;dir<4;dir++)if(s[n+2+dir]>0&&s[n+2+dir]<=s[36]&&s[n+2+dir]!=focus)return 1u<<dir;
        return 0;
    }
    if(page==DS2ShopPage&&focus<=s[40]){
        if(top<s[34]&&focus>6)return DS2Up;
        if(top>s[34]&&focus+6<=s[40])return DS2Down;
        if(s[36]>0)return DS2Left;
        if(focus<s[40])return DS2Right;
        if(focus>6)return DS2Up;
    }
    return 0;
}

static inline int ds2_touch_direction(float dx,float dy,float unit) {
    float ax=fabsf(dx),ay=fabsf(dy);
    if(fmaxf(ax,ay)<.46f*unit)return 0;
    if(ax>1.2f*ay)return dx<0?3:4;
    if(ay>1.2f*ax)return dy<0?1:2;
    return 0;
}

static inline int ds2_touch_fan(float dx,float dy,float unit) {
    if(hypotf(dx,dy)<.72f*unit)return -1;
    float angle=atan2f(dy,dx)*57.2957795f;
    if(angle< -15||angle>105)return -1;
    int index=(int)lroundf(angle/30);
    return index<0?0:index>3?3:index;
}

static inline float ds2_touch_gain(int percent) {
    if(percent<25)percent=25;
    if(percent>2500)percent=2500;
    return percent<=300?percent*.01f:3.f+sqrtf((percent-300)*.01f);
}