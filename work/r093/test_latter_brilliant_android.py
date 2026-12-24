"""Offline Java regression for the Latter_Brilliant preset and existing save controls."""

from test85_save_page import TEST, STUB, run
from test_hold_interact import EXTRA_GAME


CHECKS = r'''
    private static final int INTERACT=SomLayout.USE;
    private static final int A_BIT=0x1000;

    private static void mobileInit()throws Exception{
        g=new GameActivity();
        g.s[0]=g.s[6]=g.s[16]=g.s[8]=1;
        g.s[26]=20000;g.s[27]=40000;
        pad=new SomPad(g,false,true);
        java.lang.reflect.Field layout=SomPad.class.getDeclaredField("q");
        layout.setAccessible(true);
        q=(SomLayout)layout.get(pad);
        pad.configure(7,100,100);pad.onSizeChanged(2376,1080,0,0);pad.resume();tick(32);
    }

    private static void use(int action){
        event(action,0,q.x[INTERACT],q.y[INTERACT]);
    }

    private static void mobile()throws Exception{
        mobileInit();
        ok(q.latterBrilliant&&!q.dv&&!q.swipes&&!q.pauseAlways&&q.rigLocator,"fixed preset is distinct");
        ok(q.hidden[SomLayout.FIRE]&&q.hidden[SomLayout.RELOAD]&&q.hidden[SomLayout.STASIS],"no duplicate actions");
        ok(q.overlaps(INTERACT)==-1,"Interact is unobstructed");
        event(0,0,320,730);event(2,0,320,520);
        ok(g.ly>0,"free left drag moves");event(1,0,320,520);ok(g.ly==0,"move releases");
        event(0,0,1550,540);event(2,0,1660,516);
        ok(g.x!=0&&g.lt==0,"free right drag looks without aiming");event(1,0,1660,516);
        hit(SomLayout.MAG);ok(g.keys['R'],"standby ammo taps reload");
        tick(180);aim();tap(1540,490);ok(g.rt==255,"aimed right tap fires");tick(140);

        mobileInit();g.s[21]=31;g.s[22]=2;tick(32);
        use(0);tick(440);ok(g.buttons==A_BIT&&g.holdSource==1&&g.holdTarget==31,"recognized hold");
        use(1);ok(g.buttons==0,"recognized hold releases");
        g.s[21]=0;g.s[22]=0;tick(32);use(0);
        ok(g.buttons==A_BIT&&g.holdSource==4,"normal grounded touch has immediate A");
        use(1);ok(g.buttons==0,"normal grounded release has no lingering A pulse");

        g.s[0]=0;g.menuNative=2;tick(32);
        ok(!pad.savePageOpen(),"actor gap stays outside the save UI");
        for(int i=0;i<3;i++){
            use(0);ok(g.buttons==A_BIT&&g.holdSource==4&&g.holdTarget==0,"fresh A down in actor gap");
            use(1);ok(g.buttons==0,"fresh A up in actor gap");
        }
        use(0);event(2,0,q.x[INTERACT]-q.u,q.y[INTERACT]);
        ok(g.buttons==0,"slipping cancels A");use(1);ok(g.buttons==0,"slip cannot create a new tap");
        use(0);use(3);ok(g.buttons==0,"touch cancel releases A");

        use(0);g.menuNative=2|16;tick(32);
        ok(g.buttons==0&&pad.savePageOpen(),"save opening clears held A");use(1);
        g.menuNative=2|32;tick(32);button(B,ROW,0x2000);
        g.menuNative=2;tick(32);ok(!pad.savePageOpen(),"save exit restores gameplay");
        g.s[0]=1;g.menuNative=1;tick(32);g.s[5]=1;tick(32);
        use(0);ok(g.buttons==0,"floating hold does not send grounded A");
        tick(480);use(1);ok(g.buttons==64,"floating hold uses existing L3");
        tick(200);
        g.s[5]=0;tick(32);use(0);ok(g.buttons==A_BIT,"grounded Interact restored");
        g.s[0]=0;g.menuNative=4;tick(32);ok(g.buttons==0,"real menu clears the contact");
        use(1);ok(g.buttons==0,"stale touch cannot activate menu");
    }
'''


def exercise(source, temporary):
    temporary.mkdir()
    fixture = TEST.replace("    public static void main(", CHECKS + "\n    public static void main(")
    fixture = fixture.replace("        for(boolean dv:", "        int start=checks;mobile();\n"
                              '        System.out.println("PASS "+(checks-start)+" Latter_Brilliant compat contacts");\n'
                              "        for(boolean dv:")
    output = run(source, temporary, fixture_code=fixture, game_stub=STUB + EXTRA_GAME)
    if "Latter_Brilliant compat contacts" not in output:
        raise ValueError("Latter_Brilliant fixture did not run")
    return output
