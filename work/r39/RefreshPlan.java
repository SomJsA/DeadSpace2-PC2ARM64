package io.github.ds2port;

/** Pure selection policy. Inputs are display modes in physical pixels, never the game backbuffer. */
final class RefreshPlan {
    static final class Mode {
        final int id, width, height;
        final float hz;
        Mode(int id, int width, int height, float hz) {
            this.id=id; this.width=width; this.height=height; this.hz=hz;
        }
        boolean valid() {
            return id>0 && width>0 && height>0 && Float.isFinite(hz) && hz>=24 && hz<=1000;
        }
    }
    final int requested, cap, guestHz;
    final Mode preferred;
    final boolean automatic;
    private RefreshPlan(int requested, int cap, boolean auto, Mode preferred, Mode current) {
        this.requested=requested;
        this.cap=cap;
        this.automatic=auto;
        this.preferred=preferred;
        Mode target=preferred==null ? current : preferred;
        int hz=target==null ? 60 : Math.round(target.hz);
        // DS2 fails its video capability check for a 30/45 Hz virtual adapter.
        guestHz=hz>=60 && hz<=240 ? hz : 60;
    }
    static boolean multiple(float hz,int fps) {
        int n=Math.round(hz/fps);
        return n>0 && Math.abs(hz-fps*n)<=Math.max(.55f,hz*.005f);
    }
    static RefreshPlan select(int wanted, boolean auto, Mode current, Mode[] available) {
        if(wanted!=30 && wanted!=45 && wanted!=60 && wanted!=90 && wanted!=120)wanted=30;
        if(current==null || !current.valid())
            return new RefreshPlan(wanted,Math.min(60,wanted),auto,null,null);
        Mode highest=current;
        if(available==null)available=new Mode[0];
        for(Mode m:available) if(compatible(m,current) && m.hz>highest.hz)highest=m;
        int cap=wanted;
        if(highest.hz+.6f<cap) {
            for(int f:new int[]{120,90,60,45,30})
                if(f<=wanted && (highest.hz+.6f>=f || f==30)){ cap=f;break; }
        }
        Mode best=null;
        if(auto) {
            for(int i=-1;i<available.length;i++){
                Mode m=i<0 ? current : available[i];
                if(!compatible(m,current) || m.hz<59.4f || !multiple(m.hz,cap))continue;
                // Keep the current ID on a tie. Use the lowest exact multiple.
                if(best==null || m.hz<best.hz-.55f)best=m;
            }
            // On a 60/120-only display, a 45 FPS target has less uneven pacing at 120.
            if(best==null)best=highest;
        }
        return new RefreshPlan(wanted,cap,auto,best,current);
    }
    private static boolean compatible(Mode m, Mode current) {
        return m!=null && m.valid() && m.width==current.width && m.height==current.height;
    }
}
