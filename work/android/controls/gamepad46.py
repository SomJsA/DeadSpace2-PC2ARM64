"""Add physical controller input to the generated Android project."""
from pathlib import Path

def patch(src, v, read, emit):
    f=src/'GameActivity.java'
    s=v.change(read(f),'    private TouchPad pad;', '''    private TouchPad pad;
    private HardwarePad hardware;
    native boolean nativeGamepad(boolean present,int buttons,int lt,int rt,int lx,int ly,int rx,int ry);
    @Override public void onWindowFocusChanged(boolean focus){
        super.onWindowFocusChanged(focus);
        if(hardware!=null)hardware.focus(focus);
        if(focus&&hardware!=null)hideSystemUi();
    }
    @Override public void onBackPressed(){
        if(hardware!=null)hardware.back();else super.onBackPressed();
    }
    @Override public boolean dispatchGenericMotionEvent(android.view.MotionEvent e){
        return (hardware!=null&&hardware.motion(e))||super.dispatchGenericMotionEvent(e);
    }''')
    s=v.change(s,'content.addView(pad);','hardware=new HardwarePad(this,content,pad,config.value("mode")==GamepadState.MODE);')
    s=v.change(s,'if (pad != null) { pad.reset(); nativePause(true); }',
        'if (hardware != null) { hardware.suspend(); nativePause(true); }')
    s=v.change(s,'if (pad != null) { pad.resume(); nativePause(false); }',
        'if (hardware != null) { hardware.resume(); nativePause(false); }')
    s=v.change(s,'guard.stop("game activity destroyed");','guard.stop(hardware!=null&&hardware.returning?"return_launcher":"game activity destroyed");')
    s=v.change(s,'        int vk = toVirtualKey(event.getKeyCode());','''        if(hardware!=null&&hardware.key(event))return true;
        if(event.getKeyCode()==KeyEvent.KEYCODE_BACK||event.getKeyCode()==KeyEvent.KEYCODE_VOLUME_UP||
            event.getKeyCode()==KeyEvent.KEYCODE_VOLUME_DOWN||event.getKeyCode()==KeyEvent.KEYCODE_VOLUME_MUTE)
            return super.dispatchKeyEvent(event);
        int vk = toVirtualKey(event.getKeyCode());''')
    # A storage error dialog may start the session after the Activity was resumed.
    s=v.change(s,'setContentView(content);','setContentView(content);\n        if(hasWindowFocus())hardware.resume();')
    emit(f,s)
    f=src/'Diagnostics.java'
    s=v.change(read(f),'if(!c.getPackageName().equals(x.getProcessName()))continue;',
        'if(!c.getPackageName().equals(x.getProcessName())&&!(c.getPackageName()+":game").equals(x.getProcessName()))continue;')
    s=v.change(s,'getHistoricalProcessExitReasons(c.getPackageName(),0,16)','getHistoricalProcessExitReasons(c.getPackageName(),0,32)')
    emit(f,s)

    f=src/'ReportChoices.java'
    s=v.change(read(f),'            boolean fault=run.fault() || (exit!=null && exit.abnormal && run.pid>0);','''            boolean launcher=SessionExit.launcher(run,exit);
            boolean fault=run.fault() || (!launcher && exit!=null && exit.abnormal && run.pid>0);''')
    s=v.change(s,'(fault?"  ·  异常":"")','(fault?"  ·  异常":launcher?"  ·  返回启动器":"")')
    emit(f,s)

def separate_game(xml, v):
    # The AOT engine owns detached threads. GamePower exits only this private process.
    return v.change(xml,'android:name=".GameActivity"', '''android:name=".GameActivity"
            android:process=":game"
            android:enableOnBackInvokedCallback="true"''')
