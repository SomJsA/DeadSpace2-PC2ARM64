package io.github.ds2port;
import android.content.*;
import android.graphics.*;
import android.view.*;
import android.os.Build;
import static io.github.ds2port.SomLayout.*;

final class SomArt {
    final Paint p=new Paint(Paint.ANTI_ALIAS_FLAG);
    final RectF box=new RectF();
    final Path path=new Path();
    static final int SKY=0xff93edf0, HOT=0xffffce82, BG=0xdd071922;
    SomArt(){p.setTextAlign(Paint.Align.CENTER);p.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));}
    void text(Canvas c,float x,float y,float size,String s,int color){
        p.setStyle(Paint.Style.FILL);p.setColor(color);p.setTextSize(size);
        c.drawText(s,x,y-(p.ascent()+p.descent())/2,p);
    }
    void rect(Canvas c,float x,float y,float w,float h,float radius,int bg,int fg){
        box.set(x-w/2,y-h/2,x+w/2,y+h/2);p.setColor(bg);p.setStyle(Paint.Style.FILL);c.drawRoundRect(box,radius,radius,p);
        if(fg!=0){p.setStyle(Paint.Style.STROKE);p.setStrokeWidth(Math.max(1,h*.018f));p.setColor(fg);c.drawRoundRect(box,radius,radius,p);}
    }
    void tag(Canvas c,float x,float y,float u,float span,String s,boolean lit){
        rect(c,x,y,span*u,.94f*u,.22f*u,lit?SKY:BG,lit?0xbbe9ffff:0x925fcbda);
        text(c,x,y,Math.min(.344f,(span-.10f)/Math.max(1,s.length()))*u,s,lit?0xff09212e:0xffc9f6fa);
    }
    void ring(Canvas c,float x,float y,float u,String s,boolean lit){
        rect(c,x,y,1.04f*u,1.04f*u,.52f*u,lit?SKY:0x94071a24,lit?SKY:0xa599dee6);
        text(c,x,y,(s.length()>2?.254f:.315f)*u,s,lit?0xff0e2630:0xffe6fafc);
    }
    void hint(Canvas c,float x,float y,float h,boolean pressed){
        // Stay clear of the in-world text. Brackets are not a second button.
        float w=h*.237f,r=h*.144f,d=h*.030f;
        p.setColor(pressed?0xffffdf8b:0xa6a4f7ff);
        p.setStrokeWidth(h*(pressed?.004f:.002f));p.setStyle(Paint.Style.STROKE);
        path.reset();
        for(int i=-1;i<=1;i+=2)for(int j=-1;j<=1;j+=2){
            path.moveTo(x+i*(w-d),y+j*r);path.lineTo(x+i*w,y+j*r);path.lineTo(x+i*w,y+j*(r-d));
        }
        c.drawPath(path,p);
    }
    void anchor(Canvas c,float x,float y,float u){
        path.reset();for(int j=0;j<5;j++){
            float a=(float)(j*Math.PI*.4-Math.PI*.5);
            float px=x+.352f*u*(float)Math.cos(a),py=y+.352f*u*(float)Math.sin(a);
            if(j==0)path.moveTo(px,py);else path.lineTo(px,py);
        }path.close();
        p.setStyle(Paint.Style.STROKE);p.setColor(0x8930bbdc);p.setStrokeJoin(Paint.Join.ROUND);p.setStrokeWidth(.072f*u);c.drawPath(path,p);
        p.setStrokeWidth(.023f*u);p.setColor(0xffbfffff);c.drawPath(path,p);
    }
    static void load(Context context,SomLayout q){
        SharedPreferences pref=context.getSharedPreferences("somjs.layout.v1",Context.MODE_PRIVATE);
        for(int i=0;i<COUNT;i++){
            float x=pref.getFloat("x"+i,-1),y=pref.getFloat("y"+i,-1);
            if(x>=0&&y>=0&&x<=1&&y<=1){q.nx[i]=x;q.ny[i]=y;}
        }
        if(q.w>0)q.place();
    }
    static boolean save(Context context,SomLayout q){
        SharedPreferences.Editor edit=context.getSharedPreferences("somjs.layout.v1",Context.MODE_PRIVATE).edit();
        for(int k=0;k<COUNT;k++){edit.putFloat("x"+k,q.nx[k]);edit.putFloat("y"+k,q.ny[k]);}
        return edit.commit();
    }
    static void fit(View v,SomLayout q){
        int w=v.getWidth(),h=v.getHeight();if(w==0||h==0)return;
        WindowInsets wi=v.getRootWindowInsets();
        int l=0,r=0,t=0,b=0;
        if(wi!=null){
            Insets in=Build.VERSION.SDK_INT>=30?
                    wi.getInsetsIgnoringVisibility(WindowInsets.Type.systemGestures()|WindowInsets.Type.mandatorySystemGestures()|WindowInsets.Type.statusBars()|WindowInsets.Type.displayCutout()):wi.getSystemGestureInsets();
            l=in.left;r=in.right;t=in.top;b=in.bottom;
            if(Build.VERSION.SDK_INT<30)t=Math.max(t,wi.getStableInsetTop());
            DisplayCutout cut=wi.getDisplayCutout();
            if(cut!=null){l=Math.max(l,cut.getSafeInsetLeft());t=Math.max(t,cut.getSafeInsetTop());r=Math.max(r,cut.getSafeInsetRight());b=Math.max(b,cut.getSafeInsetBottom());}
        }
        q.fit(w,h,l,t,r,b);
    }
}
