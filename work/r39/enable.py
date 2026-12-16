from pathlib import Path
r=Path(__file__).parent
old=r.parent/'r38'
def update(src,a,b):
 assert src.count(a)==1,a
 return src.replace(a,b)
t=(r/'settings.py').read_text('utf8')
t=t.replace("return dict(version=38","return dict(version=39")
line=next(l for l in t.splitlines() if l.startswith("add('mode'"))
t=update(t,line,"add('mode','操作方式','操控',{3:'SomJs小巧思',0:'灵活切换',1:'智能滑动',2:'双摇杆'},3,'轻点 RIG 展开背包、指路、暂停和换枪。向内拖动快速选槽，长按起降。左上箭头上划出拳、下划踩踏。',quick=True)")
(r/'settings.py').write_text(t,'utf8')
t=(r/'LauncherSettings.java').read_text('utf8')
t=update(t,'Object saved=p.getAll().get(id);','''Object saved=p.getAll().get(id);
            // Legacy releases serialized the old default on every save.
            if(id.equals("mode")&&!p.contains("layout39")&&Integer.valueOf(0).equals(saved))return;''')
t=update(t,'SharedPreferences.Editor edit=store.edit();','SharedPreferences.Editor edit=store.edit().putBoolean("layout39",true);')
t=update(t,'line(body,button("全部设置项  ›",','''line(body,button("SomJs小巧思  ·  编辑按键位置  ›",()->app.startActivity(new android.content.Intent(app,SomEditor.class)),false),12);
                    line(body,button("全部设置项  ›",''')
(r/'LauncherSettings.java').write_text(t,'utf8')
t=(r/'pack.py').read_text('utf8')
t=update(t,"    for f in J.glob('*.java'):","    for f in HERE.glob('Som*.java'):save(out/f.name,f.read_bytes())\n    for f in J.glob('*.java'):")
t=update(t,'if f.name=="GameActivity.java":s=integrate.activity(s)','''if f.name=="GameActivity.java":
            s=integrate.activity(s)
            s=v.change(s,'    private TouchPad pad;',"""    private TouchPad pad;
    native void nativeSom(int[] status);
    native void nativeWheel(int delta);
    SurfaceView somSurface(){return surfaceView;}
    boolean somPointer(float x,float y){return nativePointer(x,y,false);}""")
            s=v.change(s,'pad = new TouchPad(this);','pad = config.value("mode")==3?new SomPad(this):new TouchPad(this);')
        if f.name=='TouchPad.java':
            s=v.change(s,'final class TouchPad','class TouchPad')''')
t=update(t,".replace('@DEBUGGABLE@'", """.replace('</application>','<activity android:name=".SomEditor" android:exported="false" android:screenOrientation="sensorLandscape" android:theme="@android:style/Theme.DeviceDefault.NoActionBar.Fullscreen" /></application>').replace('@DEBUGGABLE@'""")
(r/'pack.py').write_text(t,'utf8')
