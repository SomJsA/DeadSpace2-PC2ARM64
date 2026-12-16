package io.github.ds2port;
import android.app.Activity;
import android.graphics.*;
import android.os.Bundle;
import android.view.*;
import android.widget.Toast;
import static io.github.ds2port.SomLayout.*;

/** Offline preview. Writes only normalized button positions, never game preferences. */
public final class SomEditor extends Activity {
    @Override protected void onCreate(Bundle b){
        super.onCreate(b);
        getWindow().setFlags(WindowManager.LayoutParams.FLAG_FULLSCREEN,WindowManager.LayoutParams.FLAG_FULLSCREEN);
        immersive();setContentView(new Board());
    }
    void immersive(){getWindow().getDecorView().setSystemUiVisibility(0x1706);}
    @Override public void onWindowFocusChanged(boolean f){super.onWindowFocusChanged(f);if(f)immersive();}
    final class Board extends View {
        final SomLayout q=new SomLayout();final SomArt a=new SomArt();
        int grab=-1,id=-1,panel=0,control=-1;
        float dx,dy,ox,oy;
        final String[] tools={"常用","展开","还原","取消","保存"};
        Board(){super(SomEditor.this);SomArt.load(getContext(),q);setContentDescription("SomJs小巧思 · 拖动按键修改位置");}
        @Override public WindowInsets onApplyWindowInsets(WindowInsets i){post(()->{SomArt.fit(this,q);invalidate();});return i;}
        @Override protected void onSizeChanged(int w,int h,int a,int b){SomArt.fit(this,q);}
        boolean show(int k){return k==RIG||(panel==0?k<BAG:k>=BAG);}
        float toolX(int k){return q.w/2+(k-2)*1.41f*q.u;}
        float toolY(){return q.b-.64f*q.u;}
        int tool(float x,float y){
            if(Math.abs(y-toolY())>.51f*q.u)return -1;
            for(int i=0;i<tools.length;i++)if(Math.abs(toolX(i)-x)<.68f*q.u)return i;
            return -1;
        }
        @Override protected void onDraw(Canvas c){
            float u=q.u;c.drawColor(0xff08171e);
            Paint p=a.p;p.setColor(0x222c6067);p.setStrokeWidth(1);
            for(float x=q.w/2;x<q.w;x+=u){c.drawLine(x,0,x,q.h,p);c.drawLine(q.w-x,0,q.w-x,q.h,p);}
            for(float y=q.h/2;y<q.h;y+=u){c.drawLine(0,y,q.w,y,p);c.drawLine(0,q.h-y,q.w,q.h-y,p);}
            a.rect(c,(q.l+q.r)/2,(q.t+q.b)/2,q.r-q.l,q.b-q.t,.27f*u,0x00000000,0x4665a8ba);
            a.text(c,q.w/2,q.t+.49f*u,.39f*u,"SomJs小巧思",SomArt.SKY);
            String hint=panel==0?"拖动按键  ·  仪表随瞄准定位，拖动后固定":"拖动背包、指路或暂停  ·  换枪区跟随 RIG";
            if(grab>=0)hint=NAMES[grab]+(q.overlaps(grab)>=0?"  ·  位置冲突":"  ·  松手放置");
            a.text(c,q.w/2,q.t+.99f*u,.265f*u,hint,0xffadcad3);
            if(panel==1)for(int n=0;n<3;n++){
                float x=q.cardX(n);
                float y=q.cardY(n);
                a.tag(c,x,y,u,1.94f,"槽位 "+(n+1),false);
            }
            for(int k=0;k<COUNT;k++)if(show(k)){
                float x=q.x[k],y=q.y[k];
                if(k==CHARGE){a.anchor(c,x,y,u);a.text(c,x,y+.53f*u,.23f*u,"静滞",SomArt.SKY);}
                else if(k>=BAG)a.tag(c,x,y,u,1.37f,NAMES[k],grab==k);
                else a.ring(c,x,y,u,k==STRIKE?"↕ 近战":NAMES[k],grab==k);
            }
            for(int i=0;i<tools.length;i++)a.tag(c,toolX(i),toolY(),u,1.31f,tools[i],i==4||panel==i);
        }
        void action(int k){
            if(k<=1)panel=k;
            else if(k==2)q.defaults();
            else if(k==3)finish();
            else if(k==4){
                if(SomArt.save(getContext(),q)){Toast.makeText(getContext(),"按键位置已保存",Toast.LENGTH_SHORT).show();finish();}
                else Toast.makeText(getContext(),"未能保存位置",Toast.LENGTH_SHORT).show();
            }
        }
        void undo(){if(grab>=0){q.nx[grab]=ox;q.ny[grab]=oy;q.place();}}
        @Override public boolean onTouchEvent(MotionEvent e){
            int type=e.getActionMasked(),idx=e.getActionIndex();
            if(type==MotionEvent.ACTION_CANCEL){undo();id=grab=control=-1;invalidate();return true;}
            if(type==MotionEvent.ACTION_DOWN){
                id=e.getPointerId(0);float x=e.getX(),y=e.getY();
                grab=-1;control=tool(x,y);
                if(control<0)for(int k=0;k<COUNT;k++)if(show(k)&&q.in(k,x,y)){
                    grab=k;dx=q.x[k]-x;dy=q.y[k]-y;ox=q.nx[k];oy=q.ny[k];break;
                }
            }else if(type==MotionEvent.ACTION_MOVE&&grab>=0){
                int j=e.findPointerIndex(id);if(j>=0)q.change(grab,e.getX(j)+dx,e.getY(j)+dy);
            }else if((type==MotionEvent.ACTION_UP||type==MotionEvent.ACTION_POINTER_UP)&&e.getPointerId(idx)==id){
                if(grab>=0&&(q.overlaps(grab)>=0||tool(q.x[grab],q.y[grab])>=0)){
                    undo();Toast.makeText(getContext(),"按键重叠，已回到原位",Toast.LENGTH_SHORT).show();
                }else if(control>=0&&control==tool(e.getX(idx),e.getY(idx)))action(control);
                id=grab=control=-1;
            }
            invalidate();return true;
        }
    }
}
