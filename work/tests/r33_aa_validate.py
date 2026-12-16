"""Check measured AA states, package contents, and the link between AA1 replay and AA2."""
from pathlib import Path
import re,json,zipfile,sys,hashlib,struct
from r33_native_review import R,A,D,sha,read,dump
sys.path.insert(0,str(R/'work/tools'))
import ds2_variant as v
import r33_fxaa as source

TRIAL=R/'work/build/r33/smart-final/native-aa3'
META=json.loads(read(TRIAL/'manifest.json'))
OUT=A/'aa-fixed'
OUT.mkdir(exist_ok=True)
def check_code(published=False):
    def entries(apk):
        with zipfile.ZipFile(apk)as z:
            assert z.testzip() is None
            return {n:sha(z.read(n)) for n in z.namelist() if not n.startswith('META-INF/')}
    trial=Path(META['apk'])
    assert v.sha(trial)==META['sha256']
    fx,tag=source.shader()
    probe=R/'work/build/r33/verify/aa1'
    # Literal FXAA bytecode used on the captured frame and on the second device pass.
    replay=bytes(map(int,re.search(r'r32_fx\[\] = \{(.+?)\};',read(probe/'verify_ps.inc'))[1].split(',')))
    assert replay==fx
    assert fx in (probe/'libds2.so').read_bytes()
    lib=(TRIAL/'libds2.so').read_bytes()
    assert sha(lib)==META['lib'] and fx in lib
    assert all(q not in lib for q in (b'[aa33]',b'r33aa.go',b'r33aa.rgb',b'DS2_PROBE_',b'[perf32]',b'r32bench.go',b'FrameExportActivity'))
    assert b'[aa] option=' in lib and b'[aa] shader=Marker-FXAA' in lib
    assert read(TRIAL/'functions_0267.c').count('ds2_edge_mask(MEM8(0x1C31677)')==3
    assert 'shader_tag(ps)=='+tag in read(TRIAL/'d3d9_gl.c')
    baseline,changed=map(entries,[v.APK,trial])
    assert baseline.keys()==changed.keys() and [k for k in changed if baseline[k]!=changed[k]]==[v.SO]
    assert changed[v.SO]==META['lib']
    assert META['signer']==v.verify(trial)==v.verify(v.APK)
    report=dict(trial_sha256=META['sha256'],fxaa_bytes=len(fx),fxaa_sha256=sha(fx),shader_tag=tag,
        library_sha256=sha(lib),same_marker_shader=True,signer=META['signer'],buttons='QualityOptions.EdgeAA',trigger_files=False)
    if published:
        c=json.loads(read(OUT/'candidate.json'))
        apk=R/'deliverables'/c['apk']
        assert sha(apk.read_bytes())==c['sha256'] and c['same_code_as']==META['sha256']
        final=entries(apk)
        assert final==c['entries'] and changed.keys()==final.keys()
        assert [k for k in final if final[k]!=changed[k]]==['AndroidManifest.xml']
        assert c['signer']==v.verify(apk)==META['signer']
        report.update(apk=apk.name,sha256=c['sha256'])
    dump('aa-fixed/checked-code.json',report)
    print('verified',len(fx),tag,report.get('apk','test'))
    return report

def stats(text):
    rows={}
    for item in re.finditer(r'\[aa\] frame=(\d+) frames=(\d+) fxaa=(\d+)',text):
        n,f,a=map(int,item.groups())
        rows[n]=dict(frame=n,frames=f,fxaa=a)
    for n,cpu,wait in re.findall(r'\[rt\] frame (\d+): render thread [\d.]+ ms busy, ([\d.]+) ms cpu per frame; game waits per frame ([\d.]+) ms',text):
        n=int(n)
        if n in rows:rows[n].update(cpu=float(cpu),wait=float(wait))
    for t,n,fps,draws in re.findall(r'(\d\d:\d\d:\d\d\.\d+).*?\[gl\] frame (\d+): ([.\d]+) fps.*? ([\d.]+) draws',text):
        n=int(n)
        if n in rows:rows[n].update(time=t,fps=float(fps),draws=float(draws))
    return list(rows.values())

def read_settings(path):
    data=path.read_bytes()
    t=data.decode('utf-16' if data.startswith((b'\xff\xfe',b'\xfe\xff')) else 'utf-16le' if data.count(0)>len(data)//5 else 'utf8',errors='replace')
    pairs=re.findall(r'^\s*([\w.]+)\s*=\s*(.*?)\s*$',t,re.M)
    return dict(pairs)

def verify_applied():
    a=D/'aa2'/'apply'
    boot=D/'aa2'/'reboot'
    menu=read(a/'ds2.log')
    flags=[int(x) for x in re.findall(r'\[aa\] option=(\d+)',menu)]
    assert '101' in ''.join(map(str,flags)),flags
    assert all((a/f'menu{i}.jpg').exists() for i in (13,14))
    assert re.search(r'settings\.txt\) -> .*settings\.txt handle ',menu)
    first=R/'work/build/r33-native/aa2-settings/apply/settings.txt'
    copied=first.parent.parent/'pre-restart/settings.txt'
    off=first.parent.parent/'off/settings.txt'
    on=first.read_bytes()
    assert on==copied.read_bytes() and sha(on)=='e5c5584527ae177a3c6faf5f676cfa40e4aafe579118a463f3e0d01555af4757'
    assert on.replace(b'QualityOptions.EdgeAA = true',b'QualityOptions.EdgeAA = false')==off.read_bytes()
    assert read_settings(first)['QualityOptions.EdgeAA']=='true' and read_settings(off)['QualityOptions.EdgeAA']=='false'
    log=read(boot/'ds2.log')
    assert re.search(r'settings\.txt\) -> .*settings\.txt handle ',log)
    assert 'backbuffer=2376x1080' in log and 'exact=1' in log
    flags2=[int(x) for x in re.findall(r'\[aa\] option=(\d+)',log)]
    print('menu',flags,'reboot',flags2)
    return dict(menu=flags,reboot=flags2,settings_on_sha256=sha(on),settings_off_sha256=sha(off.read_bytes()))

def scene(path,want,draw,amount=3):
    full=read(path/'ds2.log')
    w=read(path/'window.log')
    assert 'shader=Marker-FXAA bytes=3472' in full
    # The render callback only logs if it is called. With EdgeAA=false the
    # calling code can skip it entirely. Keep a missing echo distinct from zero.
    values=[int(a) for a in re.findall(r'\[aa\] option=(\d+)',full)]
    if want:assert values==[1],values
    else:
        assert values in ([],[0]),values
        assert not re.search(r'\[aa\] frame=\d+ frames=\d+ fxaa=[1-9]',full)
        assert 'isolated settings off' in read(path.parent/'timeline.txt')
        assert '4c639d84f61a374ab12c40563002b84bd00b83aed2bac73ffed7d21b50493df3' in read(path.parent/'timeline.txt')
    assert re.search(r'settings\.txt\) -> .*settings\.txt handle ',full)
    assert '[display] source=2376x1080 native-target=2376x1080' in read(path/'logcat.txt')
    assert 'backbuffer=2376x1080 format=21 count=1 ms=0' in full
    assert 'blit src=2376x1080 egl=2376x1080 dst=2376x1080 offset=0,0 exact=1' in full
    assert 'exact=0' not in full
    assert full.count('ds_slot_02.deadspace2saved) -> ')==2
    assert 'Addons' in full
    assert 'GL error ' not in w and '[hitch]' not in w
    raw=stats(w)
    assert len(raw)>=amount,raw
    assert all('fps' in a and 'cpu' in a and 'draws' in a and a['draws']>1000 for a in raw),raw
    assert all(a['fxaa']==(a['frames'] if draw else 0) for a in raw),raw
    assert all(a['frame']+b['frames']==b['frame'] for a,b in zip(raw,raw[1:]))
    # Each log reports the preceding five seconds. Exclude the first overlapping
    # interval to restrict the aggregate to completely enclosed quiet periods.
    inside=raw[1:]
    seconds=lambda stamp: sum(n*float(p) for n,p in zip((3600,60,1),stamp.split(':')))
    span=seconds(raw[-1]['time'])-seconds(raw[0]['time'])
    frames=sum(x['frames'] for x in inside)
    avg=lambda k:round(sum(x['frames']*x[k] for x in inside)/frames,3)
    out=dict(phase=path.name,option=want,option_echo=values,fxaa=sum(x['fxaa'] for x in inside),
             frames=frames,seconds=round(span,3),fps=round(frames/span,3),cpu=avg('cpu'),wait=avg('wait'),
             draws=avg('draws'),outside_first_interval=True,raw=raw)
    print(path.name,frames,out['fxaa'],out['fps'],out['cpu'],out['draws'])
    return out
def measure():
    verified=verify_applied()
    assert verified['reboot']==[1]
    tested=scene(D/'aa2/reboot',1,False)
    crew=D/'aa3'
    logs=read(crew/'timeline.txt')
    assert META['sha256'] in logs and META['baseline'] in logs
    for mode in ('on','off'):
        assert verified[f'settings_{mode}_sha256'] in logs+read(crew/mode/'timeline.txt')
    on=scene(crew/'on',1,True)
    off=scene(crew/'off',0,False)
    assert on['fxaa']>0 and off['fxaa']==0
    assert 'no-game-pid' in logs and 'isKeyguardShowing=false' in logs and 'BlackActivity' in logs
    # The AA3 build reuses the settings directory, UI and shader code from AA2.
    prev=TRIAL.parent/'native-aa'
    for name in ('files.c','android_main.c','d3d9_gl.c','d3d9_shader.c','d3d9_resource.c','ds2_fxaa.inc'):
        assert (TRIAL/name).read_bytes()==(prev/name).read_bytes()
    key='functions_0267.c'
    a=read(prev/key).splitlines()
    b=read(TRIAL/key).splitlines()
    different=[(x,y) for x,y in zip(a,b) if x!=y]
    assert len(a)==len(b) and len(different)==2
    assert all(x.replace('MEM32(0x20349C0)','ds2_edge_mask(MEM8(0x1C31677),MEM32(0x20349C0))')==y for x,y in different)
    for mode in ('on','off'):
        raw=(crew/mode/'tail.png').read_bytes()
        assert struct.unpack('>II',raw[16:24])==(2376,1080)
    result=dict(verified=True,transition=verified,intermediate=tested,on=on,off=off)
    dump('aa-fixed/metrics.json',result)
    return result

def report(m):
    on,off=m['on'],m['off']
    def row(caption,d):
        return f"<tr><th>{caption}</th><td>2376 × 1080</td><td>60</td><td>{d['fps']:.1f}</td><td>{d['cpu']:.2f} ms</td></tr>"
    def count(label,d):
        return f"<tr><th>{label}</th><td>{d['option']}</td><td>{d['fxaa']} / {d['frames']}</td><td>{d['seconds']:.3f} s</td><td>{d['fps']:.1f}</td><td>{d['cpu']:.2f} ms</td></tr>"
    lead="在 PJE110 上，原版菜单勾选后未触发边缘处理。独立的原生 FXAA 候选已把游戏内开关接到 Marker Patch 的 FXAA。开启后每帧执行一次，关闭后为零。"
    report=f"""
    <h2>开关与冷启动</h2>
    <p>在游戏内打开「视频设定」，将「图像质量」切到「定制」，进入「自定义渲染设定」选择「抗锯齿」。确认子菜单和视频设定后返回。这个独立版本将「开」映射到 FXAA，使用游戏保存的选项，无需修改补丁配置。没有添加启动器按钮。</p>
    <p>AA2 修正了设置目录。真机菜单开关变动后，游戏写入了 <code>QualityOptions.EdgeAA = true</code>，冷启动读到 1。提交绘制时还有独立检查，AA2 的绘制计数仍为零。AA3 把检查和提交两处都接到了游戏选项。用 AA2 保存的文件测开，再用只改了这一行的副本测关，两次都从冷启动进入 02 号存档。关闭组没有单独打印 option=0，关的证据是配置回读哈希、启动时打开设置文件和全程 FXAA 计数为零。</p>
    <div class="wrap"><table><thead><tr><th>实测状态</th><th>配置值</th><th>FXAA 绘制 / 帧</th><th>统计时间</th><th>FPS</th><th>渲染线程 CPU</th></tr></thead><tbody>
    {count('AA2 中间版 · 开',m['intermediate'])}{count('AA3 候选 · 开',on)}{count('AA3 候选 · 关',off)}
    </tbody></table></div>
    <p class="small">静止窗口内只统计首末日志之间的完整区间。两张实机原图的拍摄时刻不同，上方滑块专门用于同帧比较。计数按绘制成功的 FXAA 着色器字节码标识匹配。帧率受游戏自身上限影响，CPU 时间只覆盖渲染线程。样本无法给出 GPU 成本、续航或激烈场景下的性能差异。</p>
    <nav><a href="device/aa2/apply/menu13.jpg">菜单关</a><a href="device/aa2/apply/menu14.jpg">菜单开</a><a href="device/aa2/reboot/ds2.log">设置重载</a><a href="device/aa3/on/window.log">开 · 原始统计</a><a href="device/aa3/off/window.log">关 · 原始统计</a><a href="device/aa3/on/tail.png">开 · 实机原图</a><a href="device/aa3/off/tail.png">关 · 实机原图</a><a href="aa-fixed/metrics.json">完整计数</a><a href="aa-fixed/candidate.json">候选校验</a></nav>
    <p>本轮只验证 FXAA。D3D9 报告的多重采样为 0，SMAA、SSAA 和启动器画质选项尚未接入。各向异性过滤是纹理过滤选项，单独启用它不会开启这条抗锯齿路径。</p>
    """
    content=dict(verified=True,lead=lead,report=report,bench=row('原生 FXAA 开',on)+row('原生 FXAA 关',off))
    dump('aa-fixed/validation.json',content)
if __name__=='__main__':
    check_code(published='--published' in sys.argv)
    m=measure()
    if '--published' in sys.argv: report(m)
