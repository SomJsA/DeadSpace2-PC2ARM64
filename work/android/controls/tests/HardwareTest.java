package io.github.ds2port;
public final class HardwareTest {
    static int checks;
    static void must(boolean yes){if(!yes)throw new AssertionError("hardware test "+checks);checks++;}
    public static void main(String[] args){
        GamepadState s=new GamepadState();
        for(int i=0;i<16;i++){
            s.key(1<<i,true);must(s.buttons()==(1<<i));
            s.key(1<<i,false);must(!s.active());
        }
        s.hat(1,-1);s.key(1,true);must(s.buttons()==9);
        s.hat(0,0);must(s.buttons()==1);
        s.hat(-1,1);s.key(1,false);must(s.buttons()==6);
        s.triggers(20,45);s.key(GamepadState.LT,true);must(s.lt()==255&&s.rt()==45);
        s.key(GamepadState.RT,true);must(s.rt()==255&&s.buttons()==6);
        s.key(GamepadState.LT,false);must(s.lt()==20);
        s.ry=-123;s.clear();must(!s.active());
        must(GamepadState.axis(0.02f,-1,1,0,false)==0);
        must(GamepadState.axis(-.10f,-1,1,.15f,false)==0);
        must(GamepadState.axis(-1,-1,1,0,false)==-32767);
        must(GamepadState.axis(2,-1,1,0,false)==32767);
        must(GamepadState.axis(1,0,1,0,true)==255);
        must(GamepadState.axis(-1,-1,1,0,true)==0);
        must(GamepadState.axis(Float.NaN,0,1,0,true)==0);
        int last=-32767;
        for(int i=-100;i<=100;i++){
            int n=GamepadState.axis(i/100f,-1,1,0,false);
            must(n>=last&&n==-GamepadState.axis(-i/100f,-1,1,0,false));last=n;
        }
        must(!s.back(123)&&!s.back(167)&&s.back(1000));
        must(!s.back(1300)&&!s.back(3333)&&s.back(5333));
        must(!s.back(6000));s.clear();must(!s.back(6400));
        System.out.println("PASS hardware state checks="+checks);
    }
}
