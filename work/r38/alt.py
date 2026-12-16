"""Alternative window vote for 120 FPS only. Reuse n1 and preserve the initial test package."""
import sys
import pack
from integrate import once

def modify(t):
    t=once(t,"    private final int originalMode;",'''    private final int originalMode;
    private final float originalRate;''')
    t=once(t,"        originalMode=activity.getWindow().getAttributes().preferredDisplayModeId;",'''        originalMode=activity.getWindow().getAttributes().preferredDisplayModeId;
        originalRate=activity.getWindow().getAttributes().preferredRefreshRate;''')
    t=once(t,'            if(!active && attr.preferredDisplayModeId!=plan.preferred.id)return;', '''            if(plan.cap==120 && Math.abs(plan.preferred.hz-plan.cap)<.65f) {
                // This is the panel default on some devices. A rate preference requests
                // high cadence even if the mode ID itself would not change.
                float rate=active ? plan.cap : originalRate;
                int mode=active ? 0 : originalMode;
                if(!active && (attr.preferredDisplayModeId!=0 || attr.preferredRefreshRate!=plan.cap))return;
                attr.preferredDisplayModeId=mode;
                attr.preferredRefreshRate=rate;
                w.setAttributes(attr);
                Log.i(TAG,"[r38] window preferredRefreshRate="+rate+" modeId="+mode);
                return;
            }
            if(!active && attr.preferredDisplayModeId!=plan.preferred.id)return;''')
    t=once(t,"    public void onDisplayChanged(int id){observe();}",'''    void focused() {
        if(resumed && plan.cap==120 && plan.automatic)hint(true);
    }
    public void onDisplayChanged(int id){observe();}''')
    return t
def use_alt(out):
    original(out)
    p=out/'RefreshMatch.java'
    pack.save(p,modify(p.read_text('utf8')))
    p=out/'GameActivity.java'
    pack.save(p,once(p.read_text('utf8'),'    protected void onPause() {','''    public void onWindowFocusChanged(boolean focused) {
        super.onWindowFocusChanged(focused);
        if(focused && refreshMatch!=null)refreshMatch.focused();
    }

    @Override
    protected void onPause() {'''))
original=pack.java
if __name__=='__main__':
    pack.java=use_alt
    pack.build(sys.argv[1],sys.argv[2]=='trial')
