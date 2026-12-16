package io.github.ds2port;

public final class MoveStickTest {
    private static void check(boolean ok, String name) {
        if (!ok) throw new AssertionError(name);
    }
    public static void main(String[] args) {
        MoveStick stick = new MoveStick();
        stick.update(.05f, .06f);
        check(stick.x == 0 && stick.y == 0 && !stick.sprint, "dead zone");
        for (int i=0; i<1000; i++) stick.update(0f, .4f);
        check(stick.x == 0 && stick.y > 8000 && stick.y < 20000 && stick.buttons(0)==0, "slow walk");
        int walk=stick.y;
        stick.update(0f, .9f);
        check(stick.y>walk && stick.y<32767 && !stick.sprint, "analog progression");
        stick.update(0f, 1f);
        check(stick.y==32767 && stick.sprint && stick.buttons(0x1000)==0x1100, "immediate LB");
        stick.update(0f, .8f);
        check(stick.sprint && stick.buttons(0)==0x100, "hysteresis");
        stick.update(0f, .7f);
        check(!stick.sprint && stick.buttons(0x100)==0x100, "manual LB preserved");
        stick.update(-.75f,.75f);
        check(stick.sprint && stick.x==-stick.y && Math.abs(Math.hypot(stick.x,stick.y)-32767)<1, "radial");
        stick.update(0,-4);
        check(stick.sprint && stick.y==-32767, "saturate");
        stick.update(0,0);
        check(stick.x==0 && stick.y==0 && stick.buttons(0)==0, "release");
        stick.update(2,0);
        stick.clear();
        check(stick.x==0 && stick.y==0 && !stick.sprint && stick.buttons(0x10)==0x10, "cancel");
        System.out.println("OK: walk, analog travel, instant LB, hysteresis, manual input, diagonals, release and cancel");
    }
}
