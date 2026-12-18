package io.github.ds2port;

import android.content.Intent;
import android.hardware.input.InputManager;
import android.os.Build;
import android.os.SystemClock;
import android.util.Log;
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.widget.FrameLayout;
import android.widget.Toast;
import static android.view.KeyEvent.*;
import static android.view.MotionEvent.*;

/** Own controller zero only while foreground. Never use ordinals or Bluetooth device names. */
final class HardwarePad implements InputManager.InputDeviceListener {
    private static final String TAG="DS2Controller";
    private final GameActivity host;
    private final FrameLayout root;
    private final TouchPad touch;
    private final boolean only;
    private final InputManager manager;
    private final GamepadState state=new GamepadState();
    private Integer owner;
    private boolean live;
    boolean returning;
    private Toast warning;

    HardwarePad(GameActivity game,FrameLayout content,TouchPad pad,boolean pure){
        host=game;root=content;touch=pad;only=pure;
        manager=host.getSystemService(InputManager.class);
        if(!only)root.addView(touch);
        if(Build.VERSION.SDK_INT>=33)Modern.install(this);
        Log.i(TAG,"pure="+only+" overlay="+!only);
    }
    private static final class Modern {
        static void install(HardwarePad p){
            p.host.getOnBackInvokedDispatcher().registerOnBackInvokedCallback(
                android.window.OnBackInvokedDispatcher.PRIORITY_DEFAULT,p::back);
        }
    }
    void back(){
        if(returning||!live)return;
        if(!state.back(SystemClock.uptimeMillis())){
            if(warning!=null)warning.cancel();
            warning=Toast.makeText(host,"再按一次返回启动器，未保存的进度会丢失",Toast.LENGTH_SHORT);
            warning.show();
            Log.i(TAG,"back armed");
            return;
        }
        if(warning!=null)warning.cancel();
        returning=true;
        Log.i(TAG,"return launcher");
        host.startActivity(new Intent(host,MainActivity.class).addFlags(
            Intent.FLAG_ACTIVITY_CLEAR_TOP|Intent.FLAG_ACTIVITY_SINGLE_TOP));
        host.finish();
    }
    void resume(){
        if(live||returning)return;
        live=true;
        if(manager!=null)manager.registerInputDeviceListener(this,null);
        if(!only&&owner==null){
            if(touch.getParent()==null)root.addView(touch);
            touch.resume();
        }
    }
    void suspend(){
        if(!live)return;
        live=false;
        if(manager!=null)manager.unregisterInputDeviceListener(this);
        if(warning!=null)warning.cancel();
        release(false);
    }
    void focus(boolean hasFocus){
        if(!live||returning)return;
        if(!hasFocus){
            state.clear();
            if(owner!=null)host.nativeGamepad(true,0,0,0,0,0,0,0);
            else if(!only)touch.reset();
        }else if(owner==null&&!only)touch.resume();
    }
    private void release(boolean restore){
        state.clear();
        if(owner!=null){
            host.nativeGamepad(false,0,0,0,0,0,0,0);
            owner=null;
            Log.i(TAG,"released");
        }
        if(touch.getParent()!=null)touch.reset();
        host.nativeOverlayPad(false,0,0,0,0,0,0,0);
        if(!only&&restore&&live&&!returning){
            if(touch.getParent()==null)root.addView(touch);
            touch.resume();
        }
    }
    @Override public void onInputDeviceAdded(int id){}
    @Override public void onInputDeviceRemoved(int id){if(owner!=null&&owner==id)release(true);}
    @Override public void onInputDeviceChanged(int id){onInputDeviceRemoved(id);}

    private static int flag(int k){
        switch(k){
            case KEYCODE_DPAD_UP:return 1;
            case KEYCODE_DPAD_DOWN:return 2;
            case KEYCODE_DPAD_LEFT:return 4;
            case KEYCODE_DPAD_RIGHT:return 8;
            case KEYCODE_BUTTON_START:return 16;
            case KEYCODE_BUTTON_SELECT:return 32;
            case KEYCODE_BUTTON_THUMBL:return 64;
            case KEYCODE_BUTTON_THUMBR:return 128;
            case KEYCODE_BUTTON_L1:return 256;
            case KEYCODE_BUTTON_R1:return 512;
            case KEYCODE_DPAD_CENTER:case KEYCODE_BUTTON_A:return 4096;
            case KEYCODE_BACK:case KEYCODE_BUTTON_B:return 8192;
            case KEYCODE_BUTTON_X:return 16384;
            case KEYCODE_BUTTON_Y:return 32768;
            case KEYCODE_BUTTON_L2:return GamepadState.LT;
            case KEYCODE_BUTTON_R2:return GamepadState.RT;
            default:return 0;
        }
    }
    private static boolean isPad(KeyEvent e){
        if(e.isFromSource(InputDevice.SOURCE_GAMEPAD)||e.isFromSource(InputDevice.SOURCE_JOYSTICK))return true;
        InputDevice d=e.getDevice();
        return d!=null&&!d.isVirtual()&&(d.supportsSource(InputDevice.SOURCE_GAMEPAD)
            ||d.supportsSource(InputDevice.SOURCE_JOYSTICK));
    }
    boolean key(KeyEvent e){
        int code=e.getKeyCode();
        if(!isPad(e)){
            if(code!=KEYCODE_BACK)return false;
            if(e.getAction()==KeyEvent.ACTION_UP&&!e.isCanceled())back();
            return true;
        }
        int bit=flag(code);
        if(bit==0)return false;
        if(!accept(e.getDeviceId()))return true;
        if(e.getRepeatCount()!=0&&e.getAction()==KeyEvent.ACTION_DOWN)return true;
        if(e.getAction()==KeyEvent.ACTION_DOWN||e.getAction()==KeyEvent.ACTION_UP){
            state.key(bit,e.getAction()==KeyEvent.ACTION_DOWN&&!e.isCanceled());
            send(e.getDeviceId());
        }
        return true;
    }
    private boolean accept(int id){return live&&!returning&&(owner==null||owner==id);}
    private void send(int id){
        if(owner==null&&!state.active())return;
        boolean ok=host.nativeGamepad(true,state.buttons(),state.lt(),state.rt(),state.lx,state.ly,state.rx,state.ry);
        if(!ok){state.clear();return;}
        if(owner!=null)return;
        owner=id;
        if(touch.getParent()!=null){touch.reset();root.removeView(touch);}
        host.nativeOverlayPad(false,0,0,0,0,0,0,0);
        Log.i(TAG,"claimed overlay=false");
    }
    private static InputDevice.MotionRange range(InputDevice d,int code){
        InputDevice.MotionRange r=d.getMotionRange(code,InputDevice.SOURCE_JOYSTICK);
        return r!=null?r:d.getMotionRange(code);
    }
    private static int axis(MotionEvent e,InputDevice d,int a,int fallback,boolean trigger){
        InputDevice.MotionRange r=range(d,a);
        if(r==null&&fallback>=0){a=fallback;r=range(d,a);}
        if(r==null)return 0;
        return GamepadState.axis(e.getAxisValue(a),r.getMin(),r.getMax(),r.getFlat(),trigger);
    }
    boolean motion(MotionEvent e){
        if(!e.isFromSource(InputDevice.SOURCE_JOYSTICK))return false;
        if(!accept(e.getDeviceId()))return true;
        if(e.getActionMasked()==MotionEvent.ACTION_CANCEL){release(true);return true;}
        InputDevice d=e.getDevice();
        if(d==null||e.getActionMasked()!=MotionEvent.ACTION_MOVE)return false;
        state.lx=axis(e,d,AXIS_X,-1,false);
        state.ly=-axis(e,d,AXIS_Y,-1,false);
        state.rx=axis(e,d,AXIS_Z,AXIS_RX,false);
        state.ry=-axis(e,d,AXIS_RZ,AXIS_RY,false);
        state.triggers(axis(e,d,AXIS_LTRIGGER,AXIS_BRAKE,true),axis(e,d,AXIS_RTRIGGER,AXIS_GAS,true));
        state.hat(e.getAxisValue(AXIS_HAT_X),e.getAxisValue(AXIS_HAT_Y));
        send(e.getDeviceId());
        return true;
    }
}
