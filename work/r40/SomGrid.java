package io.github.ds2port;

/** Move-only navigation. The game owns focus. Each tap replaces the previous destination.
 * Positive cursor = one-based inventory index, negative = equipment, 0 = not available.
 * A visit to a new focus is required before generating another direction. */
final class SomGrid {
    private int target,previous,budget;
    private long until,next;
    void stop(){target=0;previous=0;budget=0;}
    static int cell(float x,float y,float w,float h){
        if(h<=0||w<=0)return 0;
        int col=Math.round(((x-w*.5f)/h-.050f)/.091f);
        int row=Math.round((y/h-.235f)/.094f);
        if(col<0||row<0||col>=5||row>=5)return 0;
        return row*5+col+1;
    }
    void tap(float x,float y,SomLayout q,long time){
        stop();target=cell(x,y,q.w,q.h);budget=11;until=time+2480;next=time;
    }
    int advance(int current,int limit,long time){
        if(target==0)return 0;
        if(time>until||budget<=0||current==target||limit>30||current>limit||current< -4||(limit>0&&target>limit)){
            stop();return 0;
        }
        if(limit<=0||current==0||time<next||current==previous)return 0;
        previous=current;budget--;next=time+181;
        if(current<0)return 8;
        int a=current-1,b=target-1;
        // Move to the valid row first if the desired column still exists there.
        if(b/5!=a/5&&(b/5)*5+(a%5)<limit)return b>a?2:1;
        return b%5>a%5?8:4;
    }
}