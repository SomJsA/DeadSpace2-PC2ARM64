package io.github.ds2port;

import android.app.Activity;
import android.hardware.display.DisplayManager;
import android.os.Build;
import android.util.Log;
import android.view.Display;
import android.view.Surface;
import android.view.Window;
import android.view.WindowManager;

/** A window-scoped display preference. Never writes Settings, even when the OEM rejects the request. */
final class RefreshMatch implements DisplayManager.DisplayListener {
    private static final String TAG="DS2Refresh";
    private final Activity activity;
    private final DisplayManager manager;
    final RefreshPlan plan;
    private final int originalMode;
    private boolean resumed,watching;
    private int lastMode=-1;
    private float lastHz=-1;
    private Surface surface;

    RefreshMatch(Activity activity, int wanted, boolean automatic, boolean vsync) {
        this.activity=activity;
        manager=activity.getSystemService(DisplayManager.class);
        originalMode=activity.getWindow().getAttributes().preferredDisplayModeId;
        RefreshPlan.Mode current=null;
        RefreshPlan.Mode[] modes=null;
        try {
            Display d=display();
            current=convert(d.getMode());
            Display.Mode[] list=d.getSupportedModes();
            modes=new RefreshPlan.Mode[list.length];
            for(int i=0;i<list.length;i++)modes[i]=convert(list[i]);
        } catch(RuntimeException ex){ Log.w(TAG,"[r38] modes unavailable",ex); }
        plan=RefreshPlan.select(wanted,automatic,current,modes);
        RefreshPlan.Mode p=plan.preferred;
        Log.i(TAG,"[r38] requested="+wanted+" cap="+plan.cap+" auto="+(automatic?1:0)
             +" vsync="+(vsync?1:0)+" adapter="+plan.guestHz+" mode="+(p==null?0:p.id)
             +" targetHz="+(p==null?0:p.hz)+" physical="+(current==null?"unknown":current.width+"x"+current.height));
    }
    private Display display(){return activity.getWindowManager().getDefaultDisplay();}
    private static RefreshPlan.Mode convert(Display.Mode m) {
        return new RefreshPlan.Mode(m.getModeId(),m.getPhysicalWidth(),m.getPhysicalHeight(),m.getRefreshRate());
    }
    void attach(Surface s) {
        surface=s;
        if(resumed)hint(true);
    }
    void detach(){surface=null;}
    private void hint(boolean active) {
        if(Build.VERSION.SDK_INT<30 || !plan.automatic || surface==null || !surface.isValid())return;
        try {
            float intended=active?plan.cap:0;
            surface.setFrameRate(intended,Surface.FRAME_RATE_COMPATIBILITY_DEFAULT);
            Log.i(TAG,"[r38] surface fps hint="+intended);
        } catch(RuntimeException ex) { Log.w(TAG,"[r38] surface hint declined",ex); }
    }
    private void request(boolean active) {
        if(plan.preferred==null)return;
        try {
            Window w=activity.getWindow();
            WindowManager.LayoutParams attr=w.getAttributes();
            if(!active && attr.preferredDisplayModeId!=plan.preferred.id)return;
            int id=active ? plan.preferred.id : originalMode;
            if(attr.preferredDisplayModeId==id)return;
            attr.preferredDisplayModeId=id;
            w.setAttributes(attr);
            Log.i(TAG,"[r38] window preferredModeId="+id);
        } catch(RuntimeException ex) { Log.w(TAG,"[r38] mode preference declined",ex); }
    }
    void resume() {
        if(resumed)return;
        resumed=true;
        if(manager!=null)try {
            manager.registerDisplayListener(this,null);
            watching=true;
        } catch(RuntimeException ex){Log.w(TAG,"[r38] observer unavailable",ex);}
        request(true); hint(true); observe();
    }
    void pause() {
        if(!resumed)return;
        resumed=false;
        if(watching) {
            manager.unregisterDisplayListener(this);
            watching=false;
        }
        hint(false);request(false);
    }
    private void observe() {
        if(!resumed)return;
        try {
            Display d=display();
            int mode=d.getMode().getModeId();
            float rate=d.getRefreshRate();
            if(mode==lastMode && Math.abs(rate-lastHz)<.05f)return;
            lastMode=mode; lastHz=rate;
            Log.i(TAG,"[r38] observed display="+d.getDisplayId()+" mode="+mode+" appHz="+rate+" physicalHz="+d.getMode().getRefreshRate());
        } catch(RuntimeException ex){Log.w(TAG,"[r38] mode read failed",ex);}
    }
    public void onDisplayChanged(int id){observe();}
    public void onDisplayRemoved(int id){}
    public void onDisplayAdded(int id){}
}
