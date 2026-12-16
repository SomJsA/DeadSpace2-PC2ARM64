"""Prepare R38 from the isolated R36 sources. No original files or existing builds are replaced."""
from integrate import once
from pathlib import Path
import shutil
HERE=Path(__file__).resolve().parent
BASE=HERE.parent/'r36'
ROOT=HERE.parents[1]
def load(n):return (BASE/n).read_text('utf8')
def save(n,s):(HERE/n).write_bytes(s.encode('utf8'))
for n in ('SMAA-license.txt','post.inc','scale.inc','shaders.py','extract.py','assets/MarkerPatch_Logo.png','assets/MarkerPatch-LICENSE.txt'):
    (HERE/n).parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(BASE/n,HERE/n)
(ROOT/'evidence/r38').mkdir(parents=True,exist_ok=True)
s=load('settings.py').replace("build/r36'","build/r38'").replace("evidence/r36'","evidence/r38'").replace("version=36,","version=38,")
i=s.index("add('fps',")
j=s.index('\n',i)
s=s[:i]+"""add('fps','帧率','显示',{30:'30 FPS',45:'45 FPS',60:'60 FPS',90:'90 FPS（实验）',120:'120 FPS（实验）'},30,
    '90 / 120 帧为实验档。超出屏幕能力会降档，实际帧率受温度、系统与画质影响。',quick=True,marker=True)
add('autoRefresh','自动匹配刷新率','显示',note='仅游戏窗口生效。优先匹配整数倍，45 帧优先请求 90 Hz。关闭后由系统选择。',marker=True)
add('vsync','垂直同步','显示',note='建议开启。关闭时请求取消 EGL 同步等待，仍保留限帧。系统合成与驱动可能继续同步。',marker=True)"""+s[j:]
s=once(s,'超采样和锐化由安卓端实现。','参考 VSyncRefreshRateFix 校正游戏帧间隔，安卓端负责限帧、屏幕刷新率和垂直同步。超采样和锐化由安卓端实现。')
s=once(s,'FXAA、SMAA 与补丁功能参考','FXAA、SMAA、VSyncRefreshRateFix 与其他补丁功能参考')
save('settings.py',s)
s=load('LauncherSettings.java').replace('0.2.15','0.2.16')
s=once(s,'int[] snapshot(){','int[] snapshot(int cap){')
s=once(s,'v[i]=items.get(i).value();','v[i]="fps".equals(items.get(i).id)?cap:items.get(i).value();')
save('LauncherSettings.java',s)
s=load('profile.inc')
s=once(s,'static char r34_config[4096];','''static char r34_config[4096];
static unsigned r38_hz=60;
int r38_set_adapter(int hz) {
    if(r34_ready||hz<60||hz>240)return 0;
    r38_hz=(unsigned)hz;
    return 1;
}
unsigned r38_adapter_hz(void){return r38_hz;}
int r38_vsync(void){return r34_ready?r34_values[R34_vsync]:1;}''')
s=once(s,r'Window.Hz = 60\r\nWindow.VSync = true',r'Window.Hz = %u\r\nWindow.VSync = %s')
s=once(s,'",r34_w,r34_h);','",r34_w,r34_h,r38_hz,r34_get(R34_vsync)?"true":"false");')
s=once(s,'    r34_ready=1;','''    r34_ready=1;
    void_log("[r38] adapter=%u cap=%d vsync=%d match=%d budgetUs=%d",r38_hz,r34_get(R34_fps),
             r38_vsync(),r34_get(R34_autoRefresh),1000000/r34_get(R34_fps));''')
s=once(s,'    if(!strcasecmp(key,"Window.Hz"))return 60;', '''    if(!strcasecmp(key,"Window.Hz"))return r38_hz;
    if(!strcasecmp(key,"Window.VSync"))return (uint32_t)r38_vsync();''')
s=once(s,'if(!strcasecmp(key,"Window.VSync")||!strcasecmp(key,"Window.Fullscreen")','if(!strcasecmp(key,"Window.Fullscreen")')
s=once(s,'    if(r34_ready && count==2 && ms>16 && ms<17)return ms*60.0/r34_get(R34_fps);','''    /* The normal limiter multiplies its target by two. Normalize that call
     * once, independently of display Hz. Leave clock scaling and other calls alone. */
    if(r34_ready && count==2 && ms>0 && ms<40){
        static int reported;
        double target=1000.0/(double)r34_get(R34_fps);
        if(!__atomic_exchange_n(&reported,1,__ATOMIC_RELAXED))
            void_log("[r38] game limiter count=2 base=%.4f target=%.4f ms",ms,target);
        return target;
    }''')
save('profile.inc',s)
s=load('port.py')
s=once(s,'    return files,extra\n','    import integrate\n    integrate.native(files,H)\n    return files,extra\n')
save('port.py',s)
s=load('pack.py').replace('0.2.15','0.2.16').replace('0.2.14','0.2.15').replace('vc=16 if trial else 17','vc=17 if trial else 18').replace('at 16','at 17')
s=once(s,'    for f in J.glob',"""    import integrate
    for n in ('RefreshPlan.java','RefreshMatch.java'):
        save(out/n,(HERE/n).read_bytes())
    for f in J.glob""")
s=once(s,'        save(out/f.name,s)','        if f.name=="GameActivity.java":s=integrate.activity(s)\n        save(out/f.name,s)')
save('pack.py',s)
print("R38 sources prepared")
