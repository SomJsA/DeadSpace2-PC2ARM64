package io.github.ds2port;
import static io.github.ds2port.RumbleEngine.*;

public final class RumbleTest {
    static int checks;
    static void ok(boolean condition,String message){
        checks++;if(!condition)throw new AssertionError("check "+checks+": "+message);
    }
    static class Sink implements Output {
        final int count;
        int l,r,ms,plays,stops;
        boolean fail,badCancel;
        Sink(int n){count=n;}
        public int channels(){return count;}
        public int amplitudeMask(){return count==2?3:1;}
        public void play(int left,int right,int duration){
            if(fail)throw new SecurityException("vendor denied");
            l=left;r=right;ms=duration;plays++;
            if(l<0||l>255||r<0||r>255||l+r==0||duration<=0||duration>220)throw new AssertionError("unsafe pulse");
        }
        public void cancel(){stops++;if(badCancel)throw new IllegalStateException("removed");}
    }
    static final class Ports implements Routes {
        Sink device=new Sink(1),pad=new Sink(2);
        int queried=-1,systemQueries;
        boolean badPad,badDevice;
        public Output controller(int id){queried=id;if(badPad)throw new IllegalStateException("detached");return pad;}
        public Output device(){systemQueries++;if(badDevice)throw new SecurityException("no device");return device;}
    }
    public static void main(String[] args){
        Ports p=new Ports();
        RumbleEngine e=new RumbleEngine(OFF,70,p);
        e.start(7,0,0);e.sample(-1,1);
        ok(!e.test()&&!e.ready()&&p.queried<0&&p.systemQueries==0,"off never queries");
        e=new RumbleEngine(AUTO,0,p);e.start(7,0,0);
        ok(!e.ready()&&!e.test(),"zero strength");
        e=new RumbleEngine(17,60,p);e.start(7,0,0);ok(!e.ready(),"unknown mode fails closed");
        e=new RumbleEngine(AUTO,100,p);e.start(17,0,0);
        ok(e.target().equals("controller")&&p.queried==17&&p.systemQueries==0,"only current owner");
        e.sample(0xffff0000,1);
        ok(p.pad.l==255&&p.pad.r==0&&p.pad.ms==96,"unsigned left");
        e.sample(0x0000ffff,10);ok(p.pad.plays==1,"rate limit changes");
        e.sample(0x0000ffff,33);ok(p.pad.l==0&&p.pad.r==255&&p.pad.plays==2,"other channel");
        e.sample(0x0000fffe,75);ok(p.pad.plays==2,"ignore jitter");
        e.sample(0x0000ffff,97);ok(p.pad.plays==3,"refresh ongoing event");
        e.sample(0,98);e.sample(0,100);
        ok(p.pad.stops==1,"immediate single stop");
        e.sample(0x40008000,101);
        ok(p.pad.l==64&&p.pad.r==128,"two motors");
        e.start(null,0x40008000,102);ok(p.pad.stops==2&&e.target().equals("device"),"disconnect");
        e.sample(0x40008000,165);ok(p.device.plays==0,"never replay stale value on next target");
        e.sample(0,170);e.sample(0x40008000,185);
        ok(p.device.l==128&&p.device.r==0,"single motor merges strongest");
        e.stop();e.stop();ok(p.device.stops==1&&!e.ready(),"suspend idempotent");
        e.start(null,-1,200);e.sample(-1,449);ok(p.device.plays==1,"still stale");
        e.sample(-1,450);ok(p.device.plays==2,"continuous native refresh can resume after TTL");
        e.stop();
        p=new Ports();p.pad=null;
        e=new RumbleEngine(AUTO,70,p);e.start(14,0,0);
        ok(e.target().equals("device")&&e.reason().equals("no_controller_motor"),"Odin fallback");
        ok(e.test()&&p.device.ms==220&&p.device.l==179,"test uses selected strength");
        e.stop();
        p=new Ports();p.pad=null;
        e=new RumbleEngine(CONTROLLER,70,p);e.start(5,0,0);
        ok(!e.test()&&p.systemQueries==0,"controller-only no silent redirect");
        e.start(null,0,10);ok(!e.ready()&&p.queried==5&&p.systemQueries==0,"no owner");
        e=new RumbleEngine(DEVICE,50,p);e.start(32,0,0);e.sample(-1,8);
        ok(p.queried==5&&p.device.l==128,"forced system ignores active controller");
        e.stop();
        p=new Ports();p.pad.fail=true;
        e=new RumbleEngine(AUTO,100,p);e.start(5,0,0);e.sample(65535,1);
        ok(p.device.plays==1&&p.pad.stops==1&&e.errors()==1&&e.reason().equals("controller_output_failed"),
           "runtime controller failure falls back once");
        e.sample(0,2);e.sample(-1,3);
        ok(p.systemQueries==1&&e.requests()==2,"fallback is cached, no probe per tick");
        e.stop();ok(e.summary().contains("channels=1 ampMask=1")&&e.summary().contains("controllerRequests=0 deviceRequests=2")
               &&e.summary().contains("peak=65535/65535"),"export retains evidence on pause");
        p=new Ports();p.pad.fail=true;
        e=new RumbleEngine(CONTROLLER,100,p);e.start(5,0,0);e.sample(1,20);
        ok(e.errors()==1&&!e.ready()&&p.systemQueries==0,"controller-only exceptions");
        p=new Ports();p.badPad=true;p.badDevice=true;
        e=new RumbleEngine(AUTO,100,p);e.start(3,0,0);
        ok(!e.ready()&&e.errors()==2,"missing services");
        p=new Ports();p.pad.fail=true;p.pad.badCancel=true;p.device.fail=true;
        e=new RumbleEngine(AUTO,100,p);e.start(3,0,0);e.sample(-1,1);
        ok(!e.ready()&&e.requests()==0&&e.errors()==3,"bounded failures including cancel");
        p=new Ports();p.pad=new Sink(1);
        e=new RumbleEngine(AUTO,70,p);e.start(3,0,0);e.sample(65535,8);
        ok(p.pad.l==179&&p.pad.r==0,"legacy single gamepad uses right channel as well");
        ok(onTime(0,96,false)==0&&onTime(255,96,false)==64&&onTime(120,96,false)<64,"fixed-speed duty");
        ok(onTime(27,220,true)==220&&onTime(128,220,false)==110,"test duration scaling");
        p=new Ports();e=new RumbleEngine(AUTO,70,p);e.start(3,0,0);
        for(int ms=0;ms<1000;ms++)e.sample(-1,ms);
        ok(p.pad.plays==16,"constant signal capped at 16 requests per second");
        for(int pct=10;pct<=100;pct+=10){
            int prev=0;
            for(int raw=0;raw<=65535;raw++){
                int value=amplitude(raw,pct);
                if(value<prev||value>255||(raw!=0&&value==0)||(raw==0&&value!=0))throw new AssertionError("amplitude");
                prev=value;
            }
            ok(prev==Math.round(pct*2.55f),"monotonic strength "+pct);
        }
        System.out.println("PASS RUMBLE_ENGINE checks="+checks+" amplitude_pairs=655360");
    }
}
