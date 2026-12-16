package io.github.ds2port;

import java.util.Arrays;

/** Point at an item or node, then follow real focus feedback. Never emits confirm.
 * Snapshot fields 32..39 describe the current page. At 40 each node contributes
 * its x,y and four one-based destinations in native up/down/left/right order. */
final class SomStation {
    static final int LIST=4,TREE=11,SHOP=8,CHOOSER=51;
    private static final int[] DIR={1,2,4,8};
    private static final int MAX=30;
    private final int[] queue=new int[MAX+1],first=new int[MAX+1];
    private int panel,state,target,tab,top,count,origin,awaiting,budget,stamp;
    private long expires,next,ackUntil;
    void stop(){target=0;awaiting=0;budget=0;}
    boolean moving(){return target!=0;}
    int goal(){return target;}
    static int idx(int node){return 40+(node-1)*6;}
    static int page(int[] s){
        if(s.length<220||s[39]!=1)return 0;
        if(s[4]==2&&s[33]>=0&&s[33]<s[34]&&s[34]<=MAX){
            if(s[32]==LIST&&s[34]<=6)return LIST;
            if(s[32]==TREE&&s[35]>0&&s[35]<=s[36]&&s[36]<=MAX)return TREE;
        }
        return shopPage(s);
    }
    static int shopPage(int[] s){
        if(s[4]!=3||s[33]<0||s[33]>2)return 0;
        if(s[32]==CHOOSER)return CHOOSER;
        if(s[32]!=SHOP||s[37]!=6||s[38]!=3||
           s[34]<0||s[34]>1365||s[35]<0||s[35]>=3||
           s[36]<0||s[36]>=6||s[40]<=0||s[40]>8192)return 0;
        return shopFocus(s)<=s[40]?SHOP:0;
    }
    // In screen-height units, both grids are centred relative to the 3D menu.
    // The store tilts back and to the left. Allow for the perspective at each cell.
    static int shopHit(int[] s,float x,float y){
        float best=1;int chosen=0;
        for(int row=0;row<3;row++)for(int col=0;col<6;col++){
            int order=(row+s[34])*6+col+1;
            if(order>s[40])continue;
            float cx=-.096f+.1034f*col+.0019f*col*col-.0056f*row;
            float cy=.300f+.102f*row+.0009f*row*col;
            float dx=(x-cx)/.052f,dy=(y-cy)/.051f;
            float dist=Math.max(Math.abs(dx),Math.abs(dy));
            if(dist<best){best=dist;chosen=order;}
        }
        return chosen;
    }
    static int shopFocus(int[] s){return (s[34]+s[35])*6+s[36]+1;}
    static int id(int[] s,int state){
        if(state==TREE)return s[35];
        if(state==LIST||state==CHOOSER)return 1+s[33];
        return state==SHOP?shopFocus(s):0;
    }
    static int hit(int[] s,float x,float y,float w,float h){
        if(w<=0||h<=0||x<0||x>w||y<0||y>h)return 0;
        float u=(x-w*.5f)/h,v=y/h;
        switch(page(s)){
            case LIST:{
                if(u<-.319f||u>.496f)return 0;
                int row=Math.round((v-.224f)/.0596f);
                if(row<0||row>=s[34]||Math.abs(v-(.224f+row*.0596f))>.0297f)return 0;
                return 1+row;
            }
            case TREE:{
                int best=0;float error=1;
                for(int i=1;i<=s[36];i++){
                    int start=idx(i),col=s[start],row=s[start+1];
                    if(col<0||col>9||row<0||row>6)continue;
                    float dx=(u-(-.271f+.091f*col))/.044f;
                    float dy=(v-(.530f-.0638f*row))/.0318f;
                    float e=dx*dx+dy*dy;
                    if(e<error){error=e;best=i;}
                }
                return best;
            }
            case CHOOSER:{
                int i=Math.round((u+.045f)/.219f);
                if(i<0||i>2||Math.abs(v-.410f)>.098f||Math.abs(u+.045f-.219f*i)>.097f)return 0;
                return i+1;
            }
            case SHOP:return shopHit(s,u,v);
            default:return 0;
        }
    }
    private int graphStamp(int[] s){
        int value=17;
        for(int i=40;i<40+6*s[36];i++)value=value*31+s[i];
        return value;
    }
    void tap(int[] s,float x,float y,float w,float h,long now){
        stop();
        int k=page(s),point=hit(s,x,y,w,h);
        if(point<=0||point==id(s,k))return;
        state=k;panel=s[4];tab=s[33];top=s[34];target=point;
        count=k==TREE?s[36]:k==SHOP?s[40]:s[34];
        stamp=k==TREE?graphStamp(s):0;
        origin=id(s,k);budget=k==TREE?MAX:14;
        expires=now+(k==TREE?5500:3100);next=now;
    }
    // The visible wires are not necessarily navigable. Follow the supplied directed links.
    private int treeKey(int[] s,int from){
        Arrays.fill(first,0);
        int start=0,end=0;
        queue[end++]=from;first[from]=-1;
        while(start<end){
            int v=queue[start++];
            for(int d=0;d<4;d++){
                int to=s[idx(v)+2+d];
                if(to<1||to>count||first[to]!=0)continue;
                first[to]=v==from?DIR[d]:first[v];
                if(to==target)return first[to];
                queue[end++]=to;
            }
        }
        return 0;
    }
    private int nextFocus(int[] s,int from,int dir){
        if(state==TREE)return s[idx(from)+2+Integer.numberOfTrailingZeros(dir)];
        if(dir>=4)return from+(dir==4?-1:1);
        return from+(dir==1?-1:1)*(state==SHOP?6:1);
    }
    int advance(int[] s,long now){
        if(!moving())return 0;
        if(now>expires||panel!=s[4]||page(s)!=state||
           (state==LIST&&s[34]!=count)||
           (state==TREE&&(s[33]!=tab||s[36]!=count||stamp!=graphStamp(s)))||
           (state==SHOP&&(tab!=s[33]||top!=s[34]||count!=s[40]))){
            stop();return 0;
        }
        int current=id(s,state);
        if(current==target){stop();return 0;}
        if(awaiting!=0){
            if(current==origin){if(now>=ackUntil)stop();return 0;}
            if(current!=awaiting){stop();return 0;}
            awaiting=0;origin=current;
        }
        if(current!=origin||current<=0||budget<=0){stop();return 0;}
        if(now<next)return 0;
        int dir;
        if(state==TREE)dir=treeKey(s,current);
        else if(state==SHOP){
            // Leave a short last row before moving right; enter it only on a valid column.
            int r=(current-1)/6,c=(current-1)%6,tr=(target-1)/6,tc=(target-1)%6;
            if(r>tr)dir=1;
            else if(c!=tc)dir=c<tc?8:4;
            else dir=2;
        }else if(state==CHOOSER)dir=current<target?8:4;
        else dir=current<target?2:1;
        if(dir==0){stop();return 0;}
        awaiting=nextFocus(s,current,dir);
        if(awaiting<=0){stop();return 0;}
        next=now+175;ackUntil=now+820;budget--;
        return dir;
    }
}
