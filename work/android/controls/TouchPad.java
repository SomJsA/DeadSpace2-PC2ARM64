package io.github.ds2port;

import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.RectF;
import android.graphics.Typeface;
import android.os.SystemClock;
import android.util.SparseArray;
import android.view.MotionEvent;
import android.view.View;

import java.util.ArrayList;

/** A small multitouch overlay. Each pointer owns a key until lifted or cancelled. */
class TouchPad extends View {
    private static final int HIDE = -1, LAYOUT = -2, LOOK = -3;
    private static final int PAD = -4, LEFT = -5, RIGHT = -6;
    private static final int LT = 0x10000, RT = 0x20000;
    private final GameActivity game;
    private final Paint pen = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final ArrayList<Key> keys = new ArrayList<>();
    private final SparseArray<Finger> fingers = new SparseArray<>();
    private final SparseArray<Runnable> release = new SparseArray<>();
    private boolean collapsed, moveMode, controller = true, smart = true;
    private boolean invertABXY;
    private boolean flexible=true;
    private boolean openingMinimal;
    private float swipeGain=1.f;
    void configure(int mode,int sensitivity,int opacity){
        flexible=mode==0;
        smart=mode!=2;
        controller=true;
        swipeGain=.01f*sensitivity;
        setAlpha(.01f*opacity);
    }
    void setOpeningMinimal(boolean minimal) {
        if (openingMinimal==minimal) return;
        openingMinimal=minimal;
        layoutKeys();
        invalidate();
    }
    // Called before layout. Keep the displayed buttons and the actions underneath them in sync.
    void setInvertABXY(boolean enabled) { invertABXY = enabled; }
    private final MoveStick movement = new MoveStick();
    private float leftX, rightX, axisY;
    private int lx, ly, rx, ry;
    private float unit;

    private static final class Key {
        final RectF rect;
        final String name;
        final int code;
        Key(float x, float y, float w, float h, String n, int c) {
            rect = new RectF(x-w/2, y-h/2, x+w/2, y+h/2);
            name = n;
            code = c;
        }
    }
    private static final class Finger {
        float x, y, originX, originY;
        int code;
        long start;
    }
    TouchPad(GameActivity a) {
        super(a);
        game = a;
        setContentDescription("虚拟按键");
        pen.setTypeface(Typeface.create("sans-serif-medium", Typeface.NORMAL));
        pen.setTextAlign(Paint.Align.CENTER);
    }
    @Override protected void onSizeChanged(int w, int h, int oldW, int oldH) {
        reset();
        unit = Math.min(h/8.2f, w/15.0f);
        layoutKeys();
        resume();
    }
    private void key(float x, float y, float w, String label, int code) {
        keys.add(new Key(x*unit, y*unit, w*unit, 0.97f*unit, label, code));
    }
    private void layoutKeys() {
        keys.clear();
        float right = getWidth()/unit, bottom = getHeight()/unit;
        key(right-1.16f, .76f, 1.56f, collapsed ? "按键" : "隐藏", HIDE);
        if (collapsed) return;
        if (controller && openingMinimal) {
            float x=2.26f, y=bottom-2.12f;
            // openingMinimal is published through nativeOverlayPad, so these
            // must be XInput D-pad flags rather than keyboard VK values.
            key(x,y-1.06f,1,"▲",1);
            key(x-1.06f,y,1,"◀",4);
            key(x,y+1.06f,1,"▼",2);
            key(x+1.06f,y,1,"▶",8);
            // The opening/menu layer is still a real gamepad surface.  Do not
            // send Enter/Escape here: the guest treats menu confirmation and
            // cancellation as XInput A/B, just like the regular overlay.
            key(right-1.35f,y,1.65f,"确认",0x1000);
            key(right-3.35f,y,1.65f,"取消",0x2000);
            return;
        }
        if (controller) {
            if(flexible)key(1.46f,.76f,2.1f,smart ? "智能  ›" : "双杆  ›",PAD);
            key(right/2-1.04f,.76f,1.82f,"Back",0x20);
            key(right/2+1.04f,.76f,1.82f,"Start",0x10);
            key(1.2f,2.02f,1.62f,"LT",LT);
            key(3.0f,2.02f,1.62f,"LB",0x100);
            key(right-1.2f,2.02f,1.62f,"RT",RT);
            key(right-3.0f,2.02f,1.62f,"RB",0x200);
            float x=right-2.15f, y=bottom-2.15f;
            key(x,y-1.09f,1,invertABXY ? "X" : "Y",invertABXY ? 0x4000 : 0x8000);
            key(x-1.09f,y,1,invertABXY ? "Y" : "X",invertABXY ? 0x8000 : 0x4000);
            key(x+1.09f,y,1,invertABXY ? "A" : "B",invertABXY ? 0x1000 : 0x2000);
            key(x,y+1.09f,1,invertABXY ? "B" : "A",invertABXY ? 0x2000 : 0x1000);
            if (smart) {
                // Keep both thumb zones clear. The explicit buttons still own their taps.
                float step=Math.min(1.06f,(right/2-4.65f)/4);
                for (int j=0;j<4;j++) {
                    key(2.64f+step*(j+.5f),.76f,step*.93f,
                        new String[]{"◀","▲","▼","▶"}[j],new int[]{4,1,2,8}[j]);
                }
                key(4.55f,2.02f,1.15f,"L3",0x40);
                key(right-4.55f,2.02f,1.15f,"R3",0x80);
            } else {
                key(5.58f,y-1.09f,1,"▲",1);
                key(4.49f,y,1,"◀",4);
                key(6.67f,y,1,"▶",8);
                key(5.58f,y+1.09f,1,"▼",2);
                key(2.04f,3.25f,1.36f,"L3",0x40);
                key(right-2.15f,3.25f,1.36f,"R3",0x80);
            }
            leftX=2.04f*unit;
            rightX=(right-5.6f)*unit;
            axisY=y*unit;
            return;
        }
        key(1.46f,.76f,2.1f,moveMode ? "切换菜单" : "切换移动",LAYOUT);
        key(3.64f,.76f,1.76f,"键盘  ›",PAD);
        float x = 2.26f, y = bottom-2.12f;
        key(x,y-1.06f,1,moveMode ? "W" : "▲", moveMode ? 'W' : 38);
        key(x-1.06f,y,1,moveMode ? "A" : "◀", moveMode ? 'A' : 37);
        key(x,y+1.06f,1,moveMode ? "S" : "▼", moveMode ? 'S' : 40);
        key(x+1.06f,y,1,moveMode ? "D" : "▶", moveMode ? 'D' : 39);
        key(right-1.35f,y,1.65f,moveMode ? "E" : "确认",moveMode ? 'E' : 13);
        key(right-2.45f,y+1.12f,1.84f,"空格",32);
        key(right-3.35f,y,1.65f,moveMode ? "左键" : "返回",moveMode ? 1 : 27);
        if (moveMode) {
            key(right-1.84f,y-1.15f,1.8f,"右键",2);
            key(4.65f,y+1.06f,1.65f,"Shift",16);
            key(right-3.35f,.76f,1.65f,"返回",27);
        }
    }
    @Override protected void onDraw(Canvas c) {
        if (controller && !collapsed && !smart) {
            drawAxis(c,leftX,lx,ly,held(LEFT));
            drawAxis(c,rightX,rx,ry,held(RIGHT));
        }
        for (Key k: keys) {
            boolean pressed = held(k.code) || (controller && k.code==MoveStick.LB && movement.sprint);
            float radius = .32f*unit;
            pen.setStyle(Paint.Style.FILL);
            pen.setColor(pressed ? 0xb02e9da3 : controller ? 0x38071920 : 0x78071920);
            c.drawRoundRect(k.rect, radius, radius, pen);
            pen.setStyle(Paint.Style.STROKE);
            pen.setStrokeWidth(Math.max(1f,unit*.016f));
            pen.setColor(pressed ? Color.WHITE : controller ? 0x766fc7ca : 0x946fc7ca);
            c.drawRoundRect(k.rect, radius, radius, pen);
            pen.setStyle(Paint.Style.FILL);
            pen.setTextSize(unit*(k.name.length()>=4 ? .29f : .36f));
            pen.setColor(pressed || !controller || k.code==HIDE ? 0xe6e4fbfd : 0xbce4fbfd);
            c.drawText(k.name,k.rect.centerX(),k.rect.centerY()-(pen.ascent()+pen.descent())*.5f,pen);
        }
    }
    private void drawAxis(Canvas c, float x, int ax, int ay, boolean active) {
        pen.setStyle(Paint.Style.FILL);
        pen.setColor(active ? 0x56081924 : 0x21081924);
        c.drawCircle(x,axisY,1.57f*unit,pen);
        pen.setStyle(Paint.Style.STROKE);
        boolean left = x==leftX;
        boolean sprint = left && movement.sprint;
        pen.setStrokeWidth((sprint?.047f:.02f)*unit);
        pen.setColor(sprint ? 0xffffcc73 : active ? 0xef93f6fc : 0x756fc7ca);
        c.drawCircle(x,axisY,1.57f*unit,pen);
        if (left) {
            pen.setStrokeWidth(.014f*unit);
            pen.setColor(sprint ? 0xcfffc061 : 0x66ffcd80);
            c.drawCircle(x,axisY,MoveStick.ENTER*MoveStick.TRAVEL*unit,pen);
        }
        pen.setStyle(Paint.Style.FILL);
        pen.setColor(sprint ? 0xf0ffc46a : active ? 0xca50c9cf : 0x49448089);
        float cx=x+ax*unit/32767f, cy=axisY-ay*unit/32767f;
        c.drawCircle(cx,cy,.57f*unit,pen);
        if (left) {
            pen.setTextSize(unit*(active?.29f:.24f));
            pen.setColor(active ? 0xff062027 : 0xd5e4fbfd);
            String label=sprint ? "疾跑" : (ax!=0 || ay!=0) ? "慢走" : "推远跑";
            c.drawText(label,cx,cy-(pen.ascent()+pen.descent())*.5f,pen);
        }
    }
    private int stick(float x, float y) {
        if (Math.hypot(x-leftX,y-axisY)<1.65f*unit) return LEFT;
        if (Math.hypot(x-rightX,y-axisY)<1.65f*unit) return RIGHT;
        return 0;
    }
    // Use the real XInput slot exclusively in this mode. The host latches a
    // quick button tap until the game consumes it, even at low frame rates.
    private void publishPad() {
        int flags=0;
        float moveX=0, moveY=0;
        rx=ry=0;
        for (int i=0;i<fingers.size();i++) {
            Finger f=fingers.valueAt(i);
            if (f.code>0) flags|=f.code;
            if (f.code!=LEFT && f.code!=RIGHT) continue;
            if (smart && f.code==RIGHT) continue;
            float x=(f.x-(smart ? f.originX : f.code==LEFT ? leftX : rightX))/unit;
            float y=((smart ? f.originY : axisY)-f.y)/unit;
            if (f.code==LEFT) {
                moveX=x; moveY=y;
            } else {
                float d=(float)Math.hypot(x,y);
                float gain=d<.11f ? 0 : 32767f/Math.max(1f,d);
                rx=Math.round(x*gain); ry=Math.round(y*gain);
            }
        }
        boolean previous=movement.sprint;
        movement.update(moveX,moveY);
        lx=movement.x; ly=movement.y;
        flags=movement.buttons(flags);
        if (previous!=movement.sprint)
            android.util.Log.i("DS2Port","auto sprint="+movement.sprint+" left="+lx+","+ly);
        game.nativeOverlayPad(true,flags&0xffff,(flags&LT)!=0?255:0,(flags&RT)!=0?255:0,lx,ly,rx,ry);
        invalidate();
    }
    void resume() {
        if (controller && !collapsed) publishPad();
    }
    private int hit(float x, float y) {
        for (Key k: keys) if (k.rect.contains(x,y)) return k.code;
        return 0;
    }
    private boolean held(int code) {
        for (int i=0; i<fingers.size(); i++) if (fingers.valueAt(i).code==code) return true;
        return false;
    }
    private void change(Finger f, int code, boolean tap) {
        int old=f.code;
        if (old==code) return;
        f.code=0;
        if (old>0 && !held(old)) {
            long delay=tap ? 115-(SystemClock.uptimeMillis()-f.start) : 0;
            if (delay>0) {
                Runnable up=() -> { release.remove(old); game.padKey(old,false); };
                release.put(old,up);
                postDelayed(up,delay);
            } else game.padKey(old,false);
        }
        if (code>0 && !held(code)) {
            Runnable up=release.get(code);
            if (up!=null) { removeCallbacks(up); release.remove(code); }
            else game.padKey(code,true);
        }
        f.code=code;
        f.start=SystemClock.uptimeMillis();
        invalidate();
    }
    void reset() {
        if (controller) {
            movement.clear();
            lx=ly=rx=ry=0;
            game.nativeOverlayPad(false,0,0,0,0,0,0,0);
        } else for (int i=0;i<fingers.size();i++) change(fingers.valueAt(i),0,false);
        fingers.clear();
        for (int i=0;i<release.size();i++) {
            removeCallbacks(release.valueAt(i));
            game.padKey(release.keyAt(i),false);
        }
        release.clear();
        invalidate();
    }
    private void smartMotion(MotionEvent e) {
        // Ownership stays with the original finger across the centre and over buttons.
        for (int i=0;i<e.getPointerCount();i++) {
            Finger f=fingers.get(e.getPointerId(i));
            if (f==null) continue;
            float x=e.getX(i), y=e.getY(i);
            if (f.code==RIGHT && (x!=f.x || y!=f.y)) {
                // The old path discarded short motion bursts at the beginning of
                // a swipe. Preserve every relative event and add historical
                // points when Android coalesces a fast sequence.
                float px=f.x,py=f.y;
                int h=e.getHistorySize();
                for(int j=0;j<h;j++){
                    float hx=e.getHistoricalX(i,j),hy=e.getHistoricalY(i,j);
                    if(hx!=px||hy!=py)
                        game.nativeOverlaySwipe((hx-px)*swipeGain/getHeight(),(py-hy)*swipeGain/getHeight());
                    px=hx;py=hy;
                }
                game.nativeOverlaySwipe((x-px)*swipeGain/getHeight(),(py-y)*swipeGain/getHeight());
            }
            f.x=x;
            f.y=y;
        }
    }
    @Override public boolean onTouchEvent(MotionEvent e) {
        int action=e.getActionMasked(), idx=e.getActionIndex();
        if (action==MotionEvent.ACTION_CANCEL) { reset(); resume(); return true; }
        if (smart && !collapsed) {
            if (action==MotionEvent.ACTION_DOWN) requestUnbufferedDispatch(e);
            smartMotion(e);
        }
        if (action==MotionEvent.ACTION_DOWN || action==MotionEvent.ACTION_POINTER_DOWN) {
            Finger f=new Finger();
            f.x=e.getX(idx); f.y=e.getY(idx);
            int key=hit(f.x,f.y);
            if (key==HIDE || key==LAYOUT || key==PAD) {
                reset();
                if (key==HIDE) collapsed=!collapsed;
                else if (key==PAD) {
                    if (smart) smart=false;
                    else if (controller) controller=false;
                    else { controller=true; smart=true; }
                }
                else moveMode=!moveMode;
                layoutKeys(); resume(); invalidate(); return true;
            }
            if (collapsed) return true;
            fingers.put(e.getPointerId(idx),f);
            if (smart) {
                f.originX=f.x;
                f.originY=f.y;
                int side=f.x<getWidth()*.5f ? LEFT : RIGHT;
                f.code=key>0 ? key : held(side) ? 0 : side;
            } else if (controller) f.code=key>0 ? key : stick(f.x,f.y);
            else change(f, key==0 && moveMode ? LOOK : key, false);
        } else if (action==MotionEvent.ACTION_MOVE && !smart) {
            for (int i=0;i<e.getPointerCount();i++) {
                Finger f=fingers.get(e.getPointerId(i));
                if (f==null) continue;
                float x=e.getX(i), y=e.getY(i);
                if (controller) {
                    if (f.code!=LEFT && f.code!=RIGHT) f.code=Math.max(0,hit(x,y));
                } else if (f.code==LOOK) game.padLook((x-f.x)/getWidth(),(y-f.y)/getHeight());
                else change(f, Math.max(0,hit(x,y)),false);
                f.x=x; f.y=y;
            }
        } else if (action==MotionEvent.ACTION_UP || action==MotionEvent.ACTION_POINTER_UP) {
            int id=e.getPointerId(idx);
            Finger f=fingers.get(id);
            if (f!=null) {
                if (!controller) change(f,0,true);
                fingers.remove(id);
            }
        }
        if (controller && !collapsed) publishPad();
        return true;
    }
}
