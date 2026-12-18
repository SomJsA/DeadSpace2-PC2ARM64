package io.github.ds2port;

import static io.github.ds2port.SomLayout.*;
import java.lang.reflect.*;
import android.os.SystemClock;

/** Drive the shipped overlay, with asynchronous changes to the sampled menu. */
public class PanelTest extends TouchTest {
    static Object value(String name)throws Exception{
        Field f=SomPad.class.getDeclaredField(name);f.setAccessible(true);return f.get(pad);
    }
    static SomPanel menu()throws Exception{return (SomPanel)value("panel");}
    static float keyPos(String axis,int k)throws Exception{
        Method f=SomPad.class.getDeclaredMethod(axis,int.class);f.setAccessible(true);return (float)f.invoke(pad,k);
    }
    static void button(int k)throws Exception{tap(keyPos("px",k),keyPos("py",k));}
    static int count(String[] row){int n=0;for(String label:row)if(label!=null)n++;return n;}
    static void page(int screen,int state){
        g.s[4]=screen;
        if(screen==1)g.s[22]=state;
        else{g.s[32]=state;g.s[20]++;g.s[39]=1;}
        tick(32);
    }
    // Reference taps in a 2376 x 1080 viewport. Verify the panel, including the cross and
    // page buttons, actually routes them to the item or node. No native purchase/upgrade.
    static void at(int x,int y){
        tap(q.w/2+(x-1188)*q.h/1080f,y*q.h/1080f);
    }
    static void targets()throws Exception{
        SomGrid grid=(SomGrid)value("grid");
        SomDirect direct=(SomDirect)value("direct");
        g.s[30]=1;g.s[31]=25;g.s[23]=3;page(1,3);tick(350);
        for(int i=0;i<25;i++){
            at(1242+98*(i%5),254+102*(i/5));
            ok(grid.moving(),"bag slot got the touch");
            g.s[30]=1+i;tick(215);
            ok(!grid.moving()&&g.buttons==0,"bag slot acknowledged without use");
        }
        g.s[33]=0;g.s[34]=0;g.s[35]=0;g.s[36]=0;g.s[37]=6;g.s[38]=3;g.s[40]=16;
        page(3,8);tick(350);
        int[] shelf={1084,1198,1315,1438,1564,1695};
        for(int i=0;i<16;i++){
            at(shelf[i%6]-6*(i/6),324+110*(i/6));
            ok(direct.target()==i+1&&(g.buttons&4096)==0,"single shop tap selects its cell");
            g.s[35]=i/6;g.s[36]=i%6;tick(150);
            ok(!direct.moving()&&g.buttons==0,"no purchase on navigation");
        }
        int[][] nodes={{0,0,895,572},{9,0,1780,572},{0,6,895,159},{9,6,1780,159},
                       {2,3,1095,366},{7,0,1581,572}};
        g.s[33]=4;g.s[34]=6;g.s[35]=1;g.s[36]=nodes.length;g.s[37]=4;g.s[38]=2;
        for(int i=0;i<nodes.length;i++){
            int n=SomStation.idx(i+1);
            g.s[n]=nodes[i][0];g.s[n+1]=nodes[i][1];
        }
        page(2,11);tick(350);
        for(int i=0;i<nodes.length;i++){
            at(nodes[i][2],nodes[i][3]);
            ok(direct.target()==i+1&&(g.buttons&4096)==0,"tree tap selects without spending");
            g.s[35]=i+1;tick(140);ok(!direct.moving()&&g.buttons==0,"node focus acknowledged");
        }
        // The shop extent shares a snapshot slot with the first node's x coordinate.
        g.s[33]=g.s[34]=g.s[35]=g.s[36]=0;g.s[37]=6;g.s[38]=3;g.s[40]=16;page(3,8);tick(350);
    }
    static void cross(boolean dv)throws Exception{
        init(dv);g.s[33]=0;g.s[37]=6;g.s[38]=3;g.s[40]=16;page(3,8);tick(350);
        SomDirect direct=(SomDirect)value("direct");
        for(int[] size:new int[][]{{2376,1080,211,121,90,96},{2376,1080,90,121,211,96},
                {1334,750,0,20,0,15},{1440,1080,0,60,0,40},{900,720,55,0,0,0},{2960,1080,0,0,0,0}}){
            q.fit(size[0],size[1],size[2],size[3],size[4],size[5]);
            float x=keyPos("px",1),y=keyPos("py",0),unit=keyPos("px",3)-x;
            ok(keyPos("px",2)==x&&keyPos("py",3)==y,"cross axes");
            ok(keyPos("px",0)<x&&keyPos("px",3)>x&&keyPos("py",1)<y&&keyPos("py",2)>y,"cross order");
            ok(unit>=.799f*q.u&&unit<=1.001f*q.u,"usable pad scale");
            if(size[0]==2376)ok(x+1.50f*unit<q.w/2-.50f*q.h,"clear of item description on PJE110");
            int[] bits={4,1,2,8};
            for(int i=0;i<4;i++){
                float ax=keyPos("px",i),ay=keyPos("py",i);
                ok(ax-.59f*unit>=q.l&&ay-.59f*unit>=q.t&&ax+.59f*unit<=q.r&&ay+.59f*unit<=q.b,"arm in safe area");
                for(int tab=6;tab<=8;tab++)
                    ok(Math.abs(ax-keyPos("px",tab))>.57f*unit+keyPos("span",tab)/2*q.u||
                       Math.abs(ay-keyPos("py",tab))>.59f*unit+.54f*q.u,"arm separated from tabs");
                button(i);ok(g.buttons==bits[i],"one direction only w="+size[0]+" arm="+i+" buttons="+g.buttons);tick(200);
            }
            tap(x,y);tick(35);ok(g.buttons==0&&!direct.moving(),"centre does not select");
            event(0,0,x,y-q.u);event(2,0,x,y);event(1,0,x,y);
            ok(g.buttons==0,"slide to centre cancels");
            event(0,0,x,y);event(2,0,x+q.u,y);event(1,0,x+q.u,y);
            ok(g.buttons==8,"slide to right");tick(220);
            event(0,0,x+q.u,y);event(1,0,q.w*.54f,q.h*.30f);
            ok(g.buttons==0&&!direct.moving(),"leaving the cross cannot select goods");
            targets();
        }
        q.fit(2376,1080,211,121,90,96);
        // Direct selection primes one native directional transition, never A.
        tap(1072,544);ok(direct.target()==13&&g.buttons==8,"shop item tap selects only");
        button(0);ok(!direct.moving()&&g.buttons==4,"cross takes over from item selection");
        tick(240);tap(1072,544);g.s[35]=2;tick(45);
        ok(!direct.moving()&&g.buttons==0,"intervening direction cancels double buy");
        g.s[33]=1;page(3,18);tick(320);
        button(0);button(3);ok(g.buttons==0,"sell submenu has no horizontal action");
        button(2);ok(g.buttons==2,"down within popup");page(3,20);tick(330);
        event(0,0,keyPos("px",1),keyPos("py",1));page(3,34);
        event(1,0,keyPos("px",1),keyPos("py",1));
        ok(g.buttons==0,"no stale direction over dialog");
        init(dv);g.s[33]=4;g.s[34]=6;g.s[35]=1;g.s[36]=18;g.s[37]=1;
        int n=SomStation.idx(16);g.s[n]=2;g.s[n+1]=3;g.s[SomStation.idx(1)+2]=7;page(2,11);tick(350);
        tap(1095,366);direct=(SomDirect)value("direct");
        ok(direct.target()==16&&g.buttons==1,"tap node, never spend");
        g.s[35]=16;tick(45);button(3);ok(g.buttons==8,"navigate after direct node pick");
        tick(260);button(5);ok(g.buttons==0,"occupied node remains disabled");
        init(dv);g.s[30]=1;g.s[31]=25;g.s[23]=3;page(1,3);tick(350);
        tap(1340,257);tick(32);ok(g.buttons==8,"bag tap selects second item");
        g.s[30]=2;tick(240);button(0);ok(g.buttons==4,"bag D-pad remains usable");
    }
    static void bag(boolean dv)throws Exception{
        init(dv);
        g.s[30]=1;g.s[31]=25;g.s[23]=3;
        page(1,3);tick(360);
        ok("操作".equals(menu().row[5]),"item only opens options");
        float x=keyPos("px",5),y=keyPos("py",5);
        event(0,0,x,y);g.s[30]=2;event(1,0,x,y);
        ok(g.buttons==0,"reject live target mismatch before poll");
        tick(32);button(5);ok(g.buttons==4096,"item action menu");
        page(1,8);ok(g.buttons==0&&"使用".equals(menu().row[5]),"action transition releases A");
        button(5);ok(g.buttons==0,"ignore bounce");
        tick(350);event(0,0,x,y);page(1,9);event(1,0,x,y);
        ok(g.buttons==0&&"扔下".equals(menu().row[5]),"up over drop ignored");
        tick(360);tap(1340,257);tick(60);ok(g.buttons==0,"no grid while in dialog");
        button(4);ok(g.buttons==8192,"B cancels");page(1,3);tick(360);
        g.s[30]=20;g.s[23]=1;tick(50);ok(menu().row[5]==null,"empty slot");
        button(5);tick(100);ok(g.buttons==0,"hidden action has no hit");
        g.s[30]=0;g.s[31]=0;page(1,0);tick(360);
        tap(1340,257);tick(50);ok(g.buttons==0&&!menu().grid(g.s),"journal does not target inventory");
        g.s[30]=1;g.s[31]=25;g.s[23]=2;page(1,3);tick(360);
        tap(1350,257);button(5);ok(g.buttons==0,"pending bag movement blocks A");
        page(0,0);tick(360);hit(USE);ok(g.buttons==4096,"game restored");
    }
    static void bench(boolean dv)throws Exception{
        init(dv);g.s[33]=1;g.s[34]=6;page(2,4);tick(350);
        ok(count(menu().row)==4&&"查看".equals(menu().row[5]),"list directions");
        g.s[33]=4;g.s[35]=1;g.s[36]=18;page(2,11);tick(350);
        ok("选节点".equals(menu().row[5])&&menu().row[9]==null,"node");
        event(0,0,keyPos("px",5),keyPos("py",5));g.s[35]=5;tick(32);
        event(1,0,keyPos("px",5),keyPos("py",5));ok(g.buttons==0,"node changed");
        event(0,0,keyPos("px",5),keyPos("py",5));g.s[33]++;
        event(1,0,keyPos("px",5),keyPos("py",5));ok(g.buttons==0,"another tree, same focus");
        tick(60);
        for(int code=1;code<=3;code++){
            g.s[37]=code;tick(400);button(5);
            ok(menu().disabled(5)&&g.buttons==0,"blocked upgrade "+code);
        }
        g.s[37]=4;g.s[38]=1;tick(350);
        ok(!menu().disabled(5)&&menu().row[5].contains("升级"),"upgrade offered");
        event(0,0,keyPos("px",5),keyPos("py",5));
        g.s[38]=0;event(1,0,keyPos("px",5),keyPos("py",5));
        ok(g.buttons==0,"lost last power node");
        tick(360);g.s[38]=1;tick(350);button(5);
        ok(g.buttons==4096,"only explicit upgrade tap accepts");
        page(2,18);tick(360);ok("知道了".equals(menu().row[5]),"bench notice");
        page(2,28);tick(360);ok(count(menu().row)==0,"bench exit vs store confirm");
    }
    static void shop(boolean dv)throws Exception{
        init(dv);g.s[37]=6;g.s[38]=3;g.s[40]=16;page(3,51);tick(350);
        ok(menu().named()&&menu().selected(6)&&"进入".equals(menu().row[5]),"chooser");
        ok("商店".equals(menu().row[6]),"tab is distinct from transaction");
        for(int[] sz:new int[][]{{2376,1080,211,121,90,96},{2376,1080,90,121,211,96},{1334,750,0,20,0,15},{1440,1080,0,60,0,40},{900,720,55,0,0,0}}){
            q.fit(sz[0],sz[1],sz[2],sz[3],sz[4],sz[5]);
            for(int k=6;k<=8;k++){
                float x=keyPos("px",k),y=keyPos("py",k),span=keyPos("span",k)*q.u*.5f;
                ok(x-span>=q.l&&y-q.u*.54f>=q.t&&x+span<=q.r&&y+.54f*q.u<=q.b,"named tab bounds");
                if(k>6)ok(Math.abs(x-keyPos("px",k-1))>span*2||Math.abs(y-keyPos("py",k-1))>1.08f*q.u,"separate tabs");
            }
        }
        q.fit(2376,1080,90,121,90,75);
        button(8);tick(35);ok(g.buttons==8,"first directional step");
        tick(230);ok(g.buttons==0,"no blind retry");
        g.s[33]=1;tick(32);ok(g.buttons==8,"second directional step");
        g.s[33]=2;tick(230);ok(g.buttons==4096,"enter safe exactly once");
        page(3,8);tick(360);ok(!menu().busy()&&g.buttons==0&&"取出".equals(menu().row[5]),"clear on entry");
        button(6);tick(20);ok(g.buttons==256,"previous tab");
        g.s[33]=1;tick(220);ok(g.buttons==256,"second tab");
        g.s[33]=0;tick(220);ok(g.buttons==0&&!menu().busy(),"tab navigation cannot purchase");
        tick(280);ok("购买".equals(menu().row[5]),"buy only in store");
        tap(1680,553);tick(52);ok(g.buttons==0,"blank item");
        tap(1084,324);tick(40);ok(g.buttons==0,"first tap view");
        tap(1084,324);tick(40);ok(g.buttons==4096,"second tap native buy");
        page(3,28);ok(g.buttons==0&&count(menu().row)==2,"buy dialog");
        button(5);ok(g.buttons==0,"rapid purchase blocked");
        tick(350);tap(1084,324);tick(40);ok(g.buttons==0,"item tap blocked on dialog");
        button(4);ok(g.buttons==8192,"cancel");
        g.s[33]=1;page(3,8);tick(380);
        tap(1084,324);tick(50);tap(1084,324);tick(50);ok(g.buttons==0,"no double sell");
        page(3,18);tick(360);
        ok(count(menu().row)==4&&"出售".equals(menu().row[5]),"inventory sell highlighted");
        float ax=keyPos("px",5),ay=keyPos("py",5);
        event(0,0,ax,ay);
        // Same popup and item, new highlighted command. Simulate a change before the next poll.
        g.s[32]=20;event(1,0,ax,ay);ok(g.buttons==0,"release over move never accepts sell");
        tick(40);
        ok(count(menu().row)==4&&"移动".equals(menu().row[5])&&"取消".equals(menu().row[4]),"compact move menu");
        ok(menu().row[1]!=null&&menu().row[2]!=null&&!menu().grid(g.s),"up and down only, no grid");
        button(5);ok(g.buttons==0,"no accidental move while changing selection");
        tick(350);button(4);ok(g.buttons==8192,"cancel move sends only B");
        page(3,8);tick(360);ok(g.buttons==0&&"操作".equals(menu().row[5]),"cancel returns to items");
        page(3,20);tick(350);event(0,0,ax,ay);g.s[32]=18;tick(45);event(1,0,ax,ay);
        ok(g.buttons==0&&"出售".equals(menu().row[5]),"returning to sell clears a held touch");
        g.s[33]=2;tick(40);ok("选定".equals(menu().row[5]),"do not assume safe actions");
        g.s[33]=1;tick(380);
        page(3,34);tick(360);ok(count(menu().row)==2,"sell dialog");
        event(0,0,keyPos("px",5),keyPos("py",5));event(5,1,700,600);
        event(6,1,700,600);event(1,0,keyPos("px",5),keyPos("py",5));ok(g.buttons==0,"multitouch cancelled");
        g.s[33]=2;g.s[40]=0;page(3,8);tick(350);
        ok(menu().row[5]==null&&menu().named(),"empty store");
        page(3,99);tick(350);ok(count(menu().row)==11&&!menu().named(),"unknown fallback");
    }
    static void gestures(boolean dv)throws Exception{
        init(dv);event(0,0,q.x[USE],q.y[USE]);tick(110);SomArt.tags=0;pad.onDraw(null);
        int quiet=SomArt.tags;tick(240);SomArt.tags=0;pad.onDraw(null);
        ok(SomArt.tags-quiet==4,"four direction hints appear only after hold");
        event(1,0,q.x[USE],q.y[USE]);
        init(dv);drag(USE,.21f*q.u,.03f*q.u);ok(g.buttons==4096&&(long)value("feedbackEnd")==0,"quiet tap with jitter");
        init(dv);q.map[2]=6;drag(USE,0,110);
        ok(g.keys['R']&&g.buttons==0&&g.lt==0&&g.rt==0,"reload, no aim/fire");
        tick(120);ok(!g.keys['R'],"release R");
        g.s[3]=1;tick(50);drag(USE,0,110);ok(!g.keys['R'],"link blocks reload");
        init(dv);aim();event(0,0,1650,530);g.s[3]=1;tick(32);event(1,0,1650,530);
        ok(g.rt==0&&g.buttons==0,"new link does not fire");
        for(boolean fire:new boolean[]{true,false}){
            init(dv);aim();q.project=fire;g.s[3]=1;tick(50);tap(1650,530);
            ok(fire?g.rt==255&&g.buttons==0:g.buttons==4096&&g.rt==0,"held preference");
        }
        for(int[] size:new int[][]{{2376,1080,211,121,90,96},{2376,1080,90,121,211,96},{1440,1080,0,60,0,40},{960,540,0,0,0,0}}){
            q=new SomLayout(dv);q.fit(size[0],size[1],size[2],size[3],size[4],size[5]);
            float compact=q.y[STRIKE];q.compactTop=false;q.place();
            ok(compact>=q.t+.6f*q.u&&q.y[STRIKE]>compact+.4f*q.u,"smaller inset");
            q.compactTop=true;q.change(STRIKE,0,0);
            ok(q.y[STRIKE]>=q.t+.60f*q.u&&q.y[STRIKE]<compact,"edit keeps required inset");
        }
    }
    public static void main(String[] args)throws Exception{
        poll=SomPad.class.getDeclaredMethod("poll");poll.setAccessible(true);
        for(boolean dv:new boolean[]{false,true}){cross(dv);bag(dv);bench(dv);shop(dv);gestures(dv);}
        System.out.println("PASS "+checks+" panel, held input, inset and gesture checks");
    }
}
