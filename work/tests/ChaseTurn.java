package io.github.ds2port.tests;

import android.os.SystemClock;
import android.view.MotionEvent.PointerCoords;
import com.android.uiautomator.core.UiDevice;
import com.android.uiautomator.core.UiObject;
import com.android.uiautomator.core.UiSelector;
import com.android.uiautomator.testrunner.UiAutomatorTestCase;
import java.util.ArrayList;

/** Device-test gesture. The game APK contains none of this code. */
@SuppressWarnings("deprecation")
public final class ChaseTurn extends UiAutomatorTestCase {
    private static final String GAME = "io.github.ds2port";
    private static PointerCoords point(float x,float y) {
        PointerCoords p=new PointerCoords();
        p.x=x; p.y=y; p.pressure=1; p.size=1;
        return p;
    }
    public void testTurn() {
        UiDevice device=getUiDevice();
        int w=device.getDisplayWidth(), h=device.getDisplayHeight();
        assertTrue("landscape required", w>h && h>=600);
        float u=Math.min(h/8.2f,w/15f);
        float y=h-2.15f*u, left=2.04f*u, right=w-5.6f*u;
        // One phase is steps, left angle in degrees, and right horizontal travel in percent.
        // A negative angle or travel turns left. 999 means release the movement axis.
        String plan=getParams().getString("plan","100,0,-45");
        ArrayList<PointerCoords> a=new ArrayList<>(), b=new ArrayList<>();
        for (String phase:plan.split("_")) {
            String[] v=phase.split(",");
            assertEquals(3,v.length);
            int steps=Integer.parseInt(v[0]), angle=Integer.parseInt(v[1]), turn=Integer.parseInt(v[2]);
            assertTrue(steps>0 && steps<=3000 && (angle==999 || (angle>=-180 && angle<=180)) && turn>=-100 && turn<=100);
            assertTrue(a.size()+steps<=3400);
            double rad=Math.toRadians(angle);
            float dist=angle==999 ? 0 : 1.37f*u;
            for (int i=0;i<steps;i++) {
                a.add(point(left+dist*(float)Math.sin(rad), y-dist*(float)Math.cos(rad)));
                b.add(point(right+turn*u/100f,y));
            }
        }
        assertTrue(a.size()>=2);
        UiObject game=new UiObject(new UiSelector().packageName(GAME));
        assertEquals("only for DS2",GAME,device.getCurrentPackageName());
        assertTrue("game must be foreground",game.exists());
        assertEquals(GAME,device.getCurrentPackageName());
        long begin=SystemClock.uptimeMillis();
        boolean sent=game.performMultiPointerGesture(a.toArray(new PointerCoords[0]),b.toArray(new PointerCoords[0]));
        System.out.println("DS2 touches="+a.size()+" elapsedMs="+(SystemClock.uptimeMillis()-begin)+" plan="+plan);
        assertTrue("input delivery",sent);
    }
}
