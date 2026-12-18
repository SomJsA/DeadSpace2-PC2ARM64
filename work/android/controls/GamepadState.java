package io.github.ds2port;

/** One physical player's XInput state. Direction bits may arrive on both the hat and D-pad. */
final class GamepadState {
    static final int MODE=5, LT=0x10000, RT=0x20000;
    private int keys,hat,left,right;
    int lx,ly,rx,ry;
    private long firstBack=-1;
    void key(int flag,boolean down){if(down)keys|=flag;else keys&=~flag;}
    int buttons(){return (keys|hat)&65535;}
    int lt(){return (keys&LT)!=0?255:left;}
    int rt(){return (keys&RT)!=0?255:right;}
    void triggers(int l,int r){left=l;right=r;}
    void hat(float x,float y){
        hat=(x<-.5f?4:x>.5f?8:0)|(y<-.5f?1:y>.5f?2:0);
    }
    boolean active(){return (keys|hat|left|right|lx|ly|rx|ry)!=0;}
    static int axis(float value,float min,float max,float flat,boolean trigger){
        if(!(max>min)||Float.isNaN(value)||Float.isInfinite(value))return 0;
        float pos=trigger?value-min:value;
        float total=trigger?max-min:(pos<0?-min:max);
        float dead=Math.max(flat,total*(trigger?.035f:.08f));
        if(!(Math.abs(pos)>dead&&total>dead))return 0;
        int scaled=Math.round(Math.min(1f,(Math.abs(pos)-dead)/(total-dead))*(trigger?255:32767));
        return trigger?(pos<0?0:scaled):(pos<0?-scaled:scaled);
    }
    boolean back(long now){
        if(firstBack>=0&&now>=firstBack&&now-firstBack<=2000){
            if(now-firstBack<100)return false;
            firstBack=-1;return true;
        }
        firstBack=now;return false;
    }
    void clear(){firstBack=-1;keys=hat=left=right=lx=ly=rx=ry=0;}
}
