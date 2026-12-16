from pathlib import Path
import pack
orig=pack.java
def java(out):
    orig(out)
    f=out/'GameActivity.java';s=f.read_text('utf8')
    s=s.replace('    private TouchPad pad;', '''    private TouchPad pad;
    native void nativeSom(int[] status);
    native void nativeWheel(int d);''')
    f.write_text(s,encoding='utf8')
    f=out/'TouchPad.java';s=f.read_text('utf8')
    s=s.replace('            if (key==HIDE ||', '''            if (key==0x80 || key==0x40) {
                final boolean mouse=key==0x40;
                final int[] read=new int[20];game.nativeSom(read);
                if(read[0]==0)return true;
                android.util.Log.i("DS2Port","[s39] locator start mouse="+mouse);
                if(mouse)game.padKey('B',true);else game.nativeOverlayPad(true,0x80,0,0,0,0,0,0);
                for(int z=0;z<4;z++){
                    final int bit=new int[]{1,2,8,4}[z];
                    postDelayed(()->{
                        android.util.Log.i("DS2Port","[s39] locator bit="+bit+" mouse="+mouse);
                        if(mouse)game.nativeWheel(1);else game.nativeOverlayPad(true,0x80|bit,0,0,0,0,0,0);
                    },2400+z*2400);
                    if(!mouse)postDelayed(()->game.nativeOverlayPad(true,0x80,0,0,0,0,0,0),2550+z*2400);
                }
                postDelayed(()->{if(mouse)game.padKey('B',false);publishPad();},12100);
                return true;
            }
            if (key==HIDE ||''')
    s=s.replace('    private boolean flexible=', '    private boolean flexible=')
    s=s.replace('final boolean mouse=key==0x40;', 'final boolean mouse=key==0x40;')
    # Bypass the legacy publish on pointer-up only during this menu diagnostic.
    s=s.replace('final int[] read=new int[20];','final int[] read=new int[20];')
    s=s.replace('    private void publishPad() {','    private long probing; private void publishPad() { if(SystemClock.uptimeMillis()<probing)return;')
    s=s.replace('if(mouse)game.padKey(\'B\',true);','probing=SystemClock.uptimeMillis()+12000; if(mouse)game.padKey(\'B\',true);')
    f.write_text(s,encoding='utf8')
pack.java=java
if __name__=='__main__':
    pack.android_native('d2');pack.build('p2',True,'d2')
