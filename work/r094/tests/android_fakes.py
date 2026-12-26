"""Minimal, stateful fakes only for host tests. None are included in the APK."""
STUBS = {
 "android.content.Context": """import android.os.*;
public class Context {
 public Vibrator mono;public VibratorManager manager;public int managerLookups;
 public Context getApplicationContext(){return this;}
 public <T> T getSystemService(Class<T> c){if(c==Vibrator.class)return c.cast(mono);managerLookups++;return c.cast(manager);}
}""",
 "android.os.Build": "public class Build{ public static class VERSION { public static int SDK_INT; }}",
 "android.media.AudioAttributes": """public class AudioAttributes{
 public static final int USAGE_GAME=14, CONTENT_TYPE_SONIFICATION=4;
 public static class Builder{public Builder setUsage(int u){return this;}
 public Builder setContentType(int x){return this;} public AudioAttributes build(){return new AudioAttributes();}}}""",
 "android.os.VibrationAttributes": """public class VibrationAttributes {
 public static final int USAGE_MEDIA=19;
 public static VibrationAttributes createForUsage(int type){
   if(Build.VERSION.SDK_INT<33) throw new AssertionError("media before API 33");return new VibrationAttributes();}}""",
 "android.os.VibrationEffect": """public class VibrationEffect{
 public static final int DEFAULT_AMPLITUDE=-1;
 public int amp;public long ms;
 public static VibrationEffect createOneShot(long t,int a){if(t<=0||a==0||a>255)throw new AssertionError("invalid effect");
 VibrationEffect effect=new VibrationEffect();effect.ms=t;effect.amp=a;return effect;}}""",
 "android.os.Vibrator": """public class Vibrator{
 boolean present,variable;public VibrationEffect last;public int cancelled;
 public Vibrator(boolean p,boolean v){present=p;variable=v;}
 public boolean hasVibrator(){return present;}public boolean hasAmplitudeControl(){return variable;}
 public void vibrate(VibrationEffect e,android.media.AudioAttributes a){last=e;}public void cancel(){cancelled++;}}""",
 "android.os.CombinedVibration": """import java.util.*;
public class CombinedVibration{
 Map<Integer,VibrationEffect> effects=new HashMap<>();
 public static ParallelCombination startParallel(){return new ParallelCombination();}
 public static class ParallelCombination{
 CombinedVibration v=new CombinedVibration();
 public ParallelCombination addVibrator(int id,VibrationEffect e){v.effects.put(id,e);return this;}
 public CombinedVibration combine(){return v;}}}""",
 "android.os.VibratorManager": """import java.util.*;
public class VibratorManager{
 Map<Integer,Vibrator> items=new LinkedHashMap<>();
 public Map<Integer,VibrationEffect> last;public boolean usedMedia,broken;public int cancelled;
 public void add(int id,Vibrator v){items.put(id,v);}
 public int[] getVibratorIds(){if(broken)throw new IllegalStateException("vendor");
 return items.keySet().stream().mapToInt(Integer::intValue).toArray();}
 public Vibrator getVibrator(int id){return items.get(id);}
 public void vibrate(CombinedVibration v){usedMedia=false;last=v.effects;}
 public void vibrate(CombinedVibration v,VibrationAttributes a){usedMedia=true;last=v.effects;}
 public void cancel(){cancelled++;}}""",
 "android.view.InputDevice": """import java.util.*;import android.os.*;
public class InputDevice{
 static Map<Integer,InputDevice> pads=new LinkedHashMap<>();
 public static final int SOURCE_GAMEPAD=1025,SOURCE_JOYSTICK=16777232;
 public Vibrator mono;public VibratorManager manager;public int managerLookups;
 boolean virtual;int source;
 public InputDevice(int id,boolean v,int src){pads.put(id,this);virtual=v;source=src;}
 public static int[] getDeviceIds(){return pads.keySet().stream().mapToInt(Integer::intValue).toArray();}
 public static InputDevice getDevice(int id){return pads.get(id);}
 public boolean isVirtual(){return virtual;}public boolean supportsSource(int src){return source==src;}
 public Vibrator getVibrator(){return mono;}
 public VibratorManager getVibratorManager(){managerLookups++;return manager;}}"""
}

def fake_sources(tmp):
    out=[]
    for key,body in STUBS.items():
        pkg,name=key.rsplit(".",1)
        f=tmp/(name+".java")
        f.write_text("package "+pkg+";\n"+body,encoding="utf8")
        out.append(f)
    return out
