package io.github.ds2port;

import android.graphics.Bitmap;
import android.graphics.Rect;
import android.os.Handler;
import android.os.Looper;
import android.view.PixelCopy;
import android.view.SurfaceView;
import static io.github.ds2port.SomLayout.*;

/** Read just the shoulder and counter from the game's own layer. No other apps or HUD layers.
 * Local color is only a position hint. It cannot grant an action or consume a pack. */
final class SomMeter {
    private static final int W=156,H=72;
    private final Handler ui=new Handler(Looper.getMainLooper());
    private final int[] rgb=new int[W*H];
    private final Rect crop=new Rect();
    private Bitmap sample;
    private boolean pending;
    private long next,epoch;
    private float cx,cy,mx,my;
    private int pinned=0;
    void clear(SomLayout q){
        ++epoch;next=0;
        if(pinned!=0){pinned=0;q.place();}
    }
    void track(GameActivity game,SomLayout q,SomPad pad,long now){
        if(pending||now<next||q.w<1||q.h<1||(q.custom(CHARGE)&&q.custom(MAG)))return;
        next=now+275;
        SurfaceView v=game.somSurface();
        if(v==null||!v.isAttachedToWindow()||!v.getHolder().getSurface().isValid())return;
        Rect source=v.getHolder().getSurfaceFrame();
        int w=source.width(),h=source.height();
        if(w<1||h<1)return;
        crop.set(Math.max(0,Math.round(w/2f-h*.730f)),Math.round(h*.552f),
                Math.min(w,Math.round(w/2f+h*.018f)),Math.round(h*.999f));
        if(crop.isEmpty())return;
        final long ticket=epoch;
        try{
            if(sample==null)sample=Bitmap.createBitmap(W,H,Bitmap.Config.ARGB_8888);
            pending=true;
            PixelCopy.request(v,crop,sample,result->{
                pending=false;
                if(ticket!=epoch||result!=PixelCopy.SUCCESS)return;
                sample.getPixels(rgb,0,W,0,0,W,H);
                if(!q.custom(CHARGE)&&find(true)){
                    q.x[CHARGE]=(crop.left+cx*crop.width()/W)*q.w/w;
                    q.y[CHARGE]=(crop.top+cy*crop.height()/H)*q.h/h;
                    if((pinned&1)==0)android.util.Log.i("SomJs","meter "+Math.round(q.x[CHARGE])+","+Math.round(q.y[CHARGE]));
                    pinned|=1;pad.invalidate();
                }
                if(!q.custom(MAG)&&find(false)){
                    q.x[MAG]=(crop.left+mx*crop.width()/W)*q.w/w;
                    q.y[MAG]=(crop.top+my*crop.height()/H)*q.h/h;
                    if((pinned&2)==0)android.util.Log.i("SomJs","counter "+Math.round(q.x[MAG])+","+Math.round(q.y[MAG]));
                    pinned|=2;
                }
            },ui);
        }catch(IllegalArgumentException|IllegalStateException ignored){pending=false;}
    }
    private boolean find(boolean meter){
        int x0=meter?19:110,x1=meter?53:145, y0=meter?18:5, y1=meter?69:46;
        for(int pass=0;pass<(meter?2:1);pass++){
            int sx=0,sy=0,sxx=0,syy=0,n=0;
            for(int y=y0;y<y1;y++)for(int x=x0;x<x1;x++){
                int c=rgb[y*W+x],r=(c>>16)&255,g=(c>>8)&255,b=c&255;
                boolean cyan=g>146&&b>138&&r*8<g*7&&r*8<b*7;
                boolean yellow=r>=90&&g>=85&&g*4>=r*3&&g*4<=r*5&&b*2<g;
                if(!(meter&&pass==0?yellow:cyan))continue;
                sx+=x;sy+=y;sxx+=x*x;syy+=y*y;++n;
            }
            if(n<7||n>245)continue;
            float x=(float)sx/n,y=(float)sy/n,v=(float)(sxx+syy)/n-x*x-y*y;
            if(v<.9f||v>(meter?56:104))continue;
            if(meter){cx=x+.5f;cy=y+.5f;}else{mx=x+.5f;my=y+.5f;}
            return true;
        }
        return false;
    }
}