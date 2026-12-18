"""Run the packaged touch handlers on a JVM with a controllable clock and no Android device."""
from pathlib import Path
import json, sys, tempfile, zipfile, hashlib
P=Path(__file__).resolve().parent
R=P.parents[2]
sys.path.insert(0,str(R/'work/tools'))
import ds2_variant as v
B=R/'work/build/dev-046'/sys.argv[1]
E=R/'evidence/dev-046/host'
E.mkdir(parents=True,exist_ok=True)
meta=json.loads((B/'package.json').read_bytes())
with zipfile.ZipFile(B/meta['apk']) as z:
    assert z.testzip() is None
    assert v.sha(B/meta['apk'])==meta['sha256']
    items=json.loads(z.read("assets/ds2-settings.json"))["items"]
    m=next(i for i in items if i['id']=='mode')
    assert m['values']==[3,4,5,0,1,2] and m['default']==3
    for k in ('dv','somjs'):
        data=z.read('assets/controls/'+k+'.json')
        assert data==(P/(k+'.json')).read_bytes()
        row=json.loads(data)
        assert row['profile']==k and row['edge']==row['navAlways']==(k=='dv')
        assert row['actions']==[1,2,3,4,5,0] and row['buttons']['ammo']['area']==122
    assert meta['entries']['lib/arm64-v8a/libds2.so']=='4073bc386cbd77859eaed94ce3d13f53a79052b65b246f786c242cb9c343497c'
java=Path(v.ENV['JAVA_HOME'])/'bin'
stubs={
'graphics.Canvas':'public class Canvas {}',
'os.SystemClock':'public class SystemClock{ public static long t=1000; public static long uptimeMillis(){return t;} }',
'util.Log':'public class Log{public static void i(String tag,String msg){}}',
'util.SparseArray':'''public class SparseArray<T> extends java.util.TreeMap<Integer,T>{
    public T valueAt(int i){return new java.util.ArrayList<>(values()).get(i);}
}''',
'view.WindowInsets':'public class WindowInsets{}',
'view.HapticFeedbackConstants':'public class HapticFeedbackConstants{public static int CLOCK_TICK=4,VIRTUAL_KEY=1;}',
'view.MotionEvent':'''public class MotionEvent{
    public static final int ACTION_DOWN=0,ACTION_UP=1,ACTION_MOVE=2,ACTION_CANCEL=3,ACTION_POINTER_DOWN=5,ACTION_POINTER_UP=6;
    int a,id;float x,y;
    public MotionEvent(int a,int id,float x,float y){this.a=a;this.id=id;this.x=x;this.y=y;}
    public int getActionMasked(){return a;} public int getActionIndex(){return 0;}
    public int getPointerCount(){return 1;} public int getPointerId(int i){return id;}
    public float getX(int i){return x;} public float getY(int i){return y;}
    public float getX(){return x;} public float getY(){return y;}
}'''
}
with tempfile.TemporaryDirectory(dir=E) as d:
    d=Path(d)
    paths=[]
    for key,code in stubs.items():
        p,name=key.split('.')
        path=d/(name+'.java')
        path.write_text('package android.'+p+';'+code,encoding='utf-8')
        paths.append(path)
    for name in ('SomLayout','SomPad','GamepadState','SomGrid','MoveStick','SomDirect','SomStation'):
        path=B/'src'/(name+'.java')
        if (P/path.name).exists():
            if '--draft' in sys.argv:path=P/path.name
            else:assert path.read_bytes()==(P/path.name).read_bytes()
        paths.append(path)
    tests=P/'tests'
    v.run(java/'javac.exe','-encoding','UTF-8','--release','8','-d',d,*paths,tests/'TouchTest.java',tests/'HardwareTest.java',R/'work/r41/TestSom.java')
    journals=[B/'src'/(k+'.java') for k in ('GameJournal','ReportChoices','SessionExit','TraceFrames')]
    journals.extend((tests/'ExitTest.java',P.parent/'diagnostics/JournalTest.java'))
    v.run(java/'javac.exe','-encoding','UTF-8','--release','8','-d',d,*journals)
    results=[v.run(java/'java.exe','-cp',d,'io.github.ds2port.JournalTest',d).strip()]
    for k in ('TestSom','TouchTest','HardwareTest','ExitTest'):
        results.append(v.run(java/'java.exe','-cp',d,'io.github.ds2port.'+k).strip())
    results.append('PASS profiles, 6 choices, original native digest, APK signature receipt '+meta['sha256'])
    report='\n'.join(results)+'\n'
    (E/(sys.argv[1]+('-draft' if '--draft' in sys.argv else '')+'-host.txt')).write_text(report,encoding='utf-8')
    print(report)
