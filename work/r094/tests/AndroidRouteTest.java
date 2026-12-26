package io.github.ds2port;
import android.content.Context;
import android.os.*;
import android.view.InputDevice;
import static io.github.ds2port.RumbleEngine.*;

public final class AndroidRouteTest {
    static int checks;
    static void ok(boolean c,String message){checks++;if(!c)throw new AssertionError(message);}
    static Context app=new Context();
    static AndroidRumble routes=new AndroidRumble(app);
    public static void main(String[] args){
        Vibrator local=new Vibrator(true,true);
        app.mono=local;
        InputDevice one=new InputDevice(3,false,InputDevice.SOURCE_GAMEPAD);
        one.mono=new Vibrator(true,false);
        InputDevice sensor=new InputDevice(4,false,17);
        sensor.mono=new Vibrator(true,true);
        InputDevice virtual=new InputDevice(5,true,InputDevice.SOURCE_GAMEPAD);
        virtual.mono=new Vibrator(true,true);
        for(int api:new int[]{29,30}){
            Build.VERSION.SDK_INT=api;
            ok(routes.previewController()==3,"legacy preview finds pad only");
            RumbleEngine e=new RumbleEngine(AUTO,50,routes);
            e.start(3,0,0);e.sample(65535,1);
            ok(one.mono.last.amp==-1&&one.mono.last.ms==32&&local.last==null,"legacy mono no amplitude");
            ok(one.managerLookups==0&&app.managerLookups==0,"no API31 before Android 12");
            e.stop();ok(one.mono.cancelled==api-28,"legacy stops");
        }
        one.mono=null;
        app.manager=new VibratorManager();
        Vibrator actual=new Vibrator(true,true);
        app.manager.add(0,actual);
        InputDevice pair=new InputDevice(6,false,InputDevice.SOURCE_JOYSTICK);
        VibratorManager dual=pair.manager=new VibratorManager();
        dual.add(22,new Vibrator(false,false));
        dual.add(19,new Vibrator(true,true));
        dual.add(37,new Vibrator(true,false));
        dual.add(52,new Vibrator(true,true));
        for(int api:new int[]{31,32,33,34,35}){
            Build.VERSION.SDK_INT=api;
            ok(routes.previewController()==6,"skip non-vibrating controller and virtual devices");
            RumbleEngine e=new RumbleEngine(AUTO,100,routes);
            e.start(6,0,0);
            e.sample(0x8000ffff,1);
            ok(e.summary().contains("channels=2 ampMask=1"),"capabilities retained");
            ok(dual.last.size()==2&&dual.last.get(19).amp==128&&dual.last.get(37).amp==-1,"use real vibrator ids");
            ok(dual.usedMedia==(api>=33),"attributes guarded by API");
            ok(dual.last.get(19).ms==96&&dual.last.get(37).ms==64,"amplitude fallback per motor");
            e.sample(0xffff0000,34);
            ok(dual.last.size()==1&&dual.last.containsKey(19),"zero right omitted");
            e.sample(0x0000ffff,68);
            ok(dual.last.size()==1&&dual.last.containsKey(37),"zero left omitted");
            e.sample(0,69);
            ok(dual.cancelled==api-30,"cancel both motors once");
            e.start(3,0,80);e.sample(65535,81);
            ok(actual.last.amp==255&&local.last==null&&e.target().equals("device"),"modern default on no motor");
            e.start(953,0,100);e.sample(0x40000000,110);
            ok(actual.last.amp==64,"active controller removed during query");
            e.stop();
        }
        RumbleEngine forced=new RumbleEngine(DEVICE,100,routes);
        app.manager.broken=true;
        forced.start(6,0,0);forced.sample(-1,1);
        ok(local.last.amp==255,"vendor manager failure tries default vibrator");forced.stop();
        dual.broken=true;
        pair.mono=new Vibrator(true,true);
        RumbleEngine controller=new RumbleEngine(CONTROLLER,100,routes);
        controller.start(6,0,0);
        ok(controller.test()&&pair.mono.last.amp==255&&pair.mono.last.ms==220,"vendor legacy gamepad interface");controller.stop();
        app.mono=null;one.mono=null;pair.mono=null;
        forced.start(null,0,0);ok(!forced.test(),"no system motor");
        System.out.println("PASS AndroidRumble framework fakes API 29-35 checks="+checks);
    }
}
