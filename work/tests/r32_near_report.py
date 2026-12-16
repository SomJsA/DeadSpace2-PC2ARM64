"""Reduce live PJE110 evidence. No device access. Run with python -B work/tests/r32_near_report.py."""
import csv,hashlib,json,re,math,statistics,subprocess
from pathlib import Path

R=Path(__file__).resolve().parents[2]
OUT=R/'evidence/r32-near'
D=OUT/'device'
B=R/'work/build/r32-near'
base_apk='0edcf44743dbf7b78e8c51539d9cd483748aaaf5b6ad1f5710a784043f9e3e28'
def read(f):return f.read_text(encoding='utf8',errors='replace') if f.exists() else ''
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def dump(f,rows):
    if not rows:return
    with (OUT/f).open('w',encoding='utf-8-sig',newline='') as v:
        w=csv.DictWriter(v,list(rows[0]))
        w.writeheader();w.writerows(rows)
def profile():
    d=D/'stack-02'
    samples=read(d/'samples.txt').split('\nsample:\n')[1:]
    assert len(samples)==322 and all('thread_name: d3d9-render' in x for x in samples)
    mm=[x for x in samples if x.split('callchain:')[0].strip().endswith('symbol: __memmove_aarch64_simd')]
    maps=[x for x in mm if re.search('vaddr_in_file: d49842\\s+file: [^\\n]*libds2.so\\s+symbol: d3d_buffer_flush',x)
          and 'libGLESv2_adreno.so' in x and 'symbol: render_main' in x]
    assert (len(mm),len(maps))==(221,217)
    lib=R/'build/android/libds2.so'
    m=json.loads(read(B/'bench/p1/manifest.json'))
    assert m['base_so']==sha(lib) and m['baseline']==base_apk
    tool=Path('D:/AndroidSdkHLEIG/ndk/29.0.14206865/toolchains/llvm/prebuilt/windows-x86_64/bin/llvm-objdump.exe')
    dis=subprocess.check_output([str(tool),'-d','--start-address=0xd49750','--stop-address=0xd498a0',str(lib)],text=True)
    assert re.search(r'd49840:.*\bbl\s+.*glMapBufferRange@plt',dis) and re.search(r'd49850:.*\bbl\s+.*memcpy@plt',dis)
    (OUT/'map-site.txt').write_text('libds2.so  '+m['base_so']+'\n'
        +f'{len(samples)} samples, {len(mm)} memmove, {len(maps)} via glMapBufferRange (raw FP 0xd49842 aligned down to 4 bytes on AArch64)\n'
        +dis,encoding='utf8')
def stamp(s):
    h,m,v=re.search(r'(\d\d):(\d\d):(\d\d\.\d+)',s).groups()
    return int(h)*3600+int(m)*60+float(v)
def q95(x):return sorted(x)[math.ceil(.95*len(x))-1] if x else None
def mean(x):return statistics.fmean(x) if x else None
def rnd(x,d=3):return round(x,d) if x is not None else ''
def info(d):
    s=read(d/'logcat.txt')
    case=json.loads(read(d/'case.json'))
    hit=re.findall(r'CreateDevice .*?backbuffer=(\d+x\d+) .*? ms=(\d+)',read(d/'ds2.log') or s)
    assert hit and len(set(hit))==1 and hit[0][1]=='0',(d,hit)
    surface=re.search('surface created (\\d+x\\d+)',s).group(1)
    assert surface=='2376x1080' and 'VOID_NO_RING=1' in s and 'Addons' in s and 'Adreno (TM) 740' in s
    assert (case['filename']+') -> ') in s and len(set(re.findall(r'ds_slot_\d+.deadspace2saved\) -> ',s)))==1
    start,end=map(stamp,read(d/'window.txt').strip().splitlines()[:2])
    assert 5 < end-start < 120
    lines=[(stamp(a),a)for a in s.splitlines() if re.match(r'\d+-\d+ \d+:\d+:\d+\.\d+',a) and start<=stamp(a)<=end]
    err=sum(bool(re.search(r'\[gl\].*(?:error [\da-fA-F]{4}|incomplete)|\[probe\] unmap failed|FATAL EXCEPTION|Fatal signal|MojoShader failed|link failed|shader compile failed',a))for _,a in lines)
    return dict(run=d.name,case=case['case'],buffer=hit[0][0],surface=surface,msaa=hit[0][1],errors=err),lines
def groups(lines):
    pats=[r'\[rt\] frame (\d+): render thread ([\d.]+) ms busy, ([\d.]+) ms cpu per frame; game waits per frame ([\d.]+) ms for frames',
          r'\[gl\] frame (\d+): ([\d.]+) fps; per frame ([\d.]+) ms wall, ([\d.]+) ms cpu, [\d.]+ ms machine wait, (\d+) draws, ([\d.]+) ms swap']
    rt,gl=[[(t,int(m[1]),*map(float,m.groups()[1:])) for t,a in lines if (m:=re.search(pat,a))] for pat in pats]
    return rt,gl
def base(d):
    meta,lines=info(d)
    rt,gl=groups(lines)
    # Each GL line is the interval ending at that frame. Its first interval may include the pre-roll.
    assert len(gl)>=2 and [a[1]for a in gl]==[a[1]for a in rt],d
    h=[(t,int(m[1]),float(m[2])) for t,a in lines if (m:=re.search(r'\[hitch\] frame (\d+): ([\d.]+) ms',a))]
    first,last=(h[0],h[-1]) if len(h)>=2 and h[-1][0]-h[0][0]>14 else (gl[0],gl[-1])
    dt=last[0]-first[0]
    n=last[1]-first[1]
    assert dt>8 and n>0
    vals=[v[2] for v in h[1:]] if len(h)==n+1 and all(y[1]==x[1]+1 for x,y in zip(h,h[1:])) else []
    def avg(i,a):return sum(y[i]*(y[1]-x[1]) for x,y in zip(a,a[1:]))/(a[-1][1]-a[0][1])
    return dict(**meta,start=first[1],end=last[1],intervals=n,sec=rnd(dt),fps=rnd(n/dt),ms=rnd(dt*1000/n),
        p95=rnd(q95(vals)),rt_cpu=rnd(avg(3,rt)),game_wait=rnd(avg(4,rt)),game_cpu=rnd(avg(4,gl)),draws=rnd(avg(5,gl),1),
        swap=rnd(avg(6,gl)),complete_buckets=len(gl)-1)
def phases(d):
    meta,lines=info(d)
    frames=[{k:int(v)for k,v in re.findall(r'(\w+)=(-?\d+)',a.split('[perf32] ')[1])} for _,a in lines if '[perf32] ' in a]
    rt,gl=groups(lines)
    accum=[]
    for n in sorted(set(x['n']for x in frames)):
        seq=[v for v in frames if v['n']==n and (n<0 or (v['t']-v['dt']>n*12000000+2000000 and v['t']<=(n+1)*12000000))]
        if n<0 and seq:seq=seq[1:]
        assert seq and all(y['f']==x['f']+1 for x,y in zip(seq,seq[1:])) and len({x['m'] for x in seq})==1,(d,n,'gaps')
        f0,f1=seq[0]['f']-1,seq[-1]['f']
        assert len(seq)==f1-f0
        def avg(k):return mean([z[k] for z in seq])
        def buckets(g,i):return mean([y[i] for x,y in zip(g,g[1:]) if x[1]>=f0 and y[1]<=f1])
        dur=sum(v['dt'] for v in seq)/1e6
        assert dur>8,(d,n,dur)
        aa=re.findall(r'\[probe\] frame=\d+ frames=\d+ dt=\S+ AA=(-?\d+)',read(d/'logcat.txt'))
        accum.append(dict(**meta,phase=n,mode=seq[0]['m'],start=f0,end=f1,intervals=len(seq),sec=rnd(dur,5),
            fps=rnd(len(seq)/dur),ms=rnd(avg('dt')/1000),p95=rnd(q95([x['dt']for x in seq])/1000),rt_cpu=rnd(avg('cpu')/1000),
            map_cpu=rnd(avg('map')/1000),calls=rnd(avg('cnt'),2),KiB=rnd(avg('bytes')/1024,2),poolMiB=rnd(avg('pools')/1048576,1),
            largestMiB=rnd(max(x['max'] for x in seq)/1048576,2),index_calls=rnd(avg('ib'),1),fallbacks=sum(x['fallback']for x in seq),
            draws=rnd(avg('draws'),1),aa_mode=int(aa[-1]) if aa else '',edge=rnd(avg('aa')),fxaa=rnd(avg('fx')),
            game_wait=rnd(buckets(rt,4)),game_cpu=rnd(buckets(gl,4)),swap=rnd(buckets(gl,6))))
    return accum
def measure():
    b=[];p=[]
    for d in sorted(D.iterdir()):
        if not d.is_dir() or not (d/'window.txt').exists() or not (d/'return.txt').exists():continue
        if '[perf32]' in read(d/'logcat.txt'):p.extend(phases(d))
        elif (d.name in ('main-02','main-15','clean-30') or d.name.startswith('res-')):b.append(base(d))
    dump('baseline.csv',b)
    dump('probe.csv',p)
    for v in b+p:print(v['run'],v.get('phase',''),*[v.get(k,'')for k in ('buffer','fps','rt_cpu','map_cpu','game_wait','draws','edge','fxaa','errors')])
    return b,p

def stations():
    from r32_saves import examine
    from r32_save_integrity import reader
    import struct
    originals=json.loads(read(R/'evidence/r32-saves/cases.json'))
    assert len(originals)==24
    new=B/'phone-saves/shop-08/ds_slot_01.deadspace2saved'
    m=examine(new,'main')
    assert m['sha256']=='3858ee7cc428f7031949a1404d626a9bd5eccc5202dd42a9e9f09418ae21a643'
    after=new.read_bytes()
    path8=R/'work/build/r32-saves/cases/main-08/ds_slot_08.deadspace2saved'
    before=path8.read_bytes()
    assert after[0x28ac:0x28bc]==before[0x28ac:0x28bc]
    expected=struct.unpack_from('<3I',after,0x2844)+struct.unpack_from('<I',after,0x2854)
    c=reader.recompute(after)
    keys=['checksum0','checksum1','checksum2','save_data_hash']
    assert all(c[k]==v for k,v in zip(keys,expected))
    creation=read(D/'shop-08/ds2.log')
    opened=read(D/'reload-08/ds2.log')
    assert m['filename']+'): 0 matches' in creation and m['filename']+') -> ' in creation
    assert opened.count(m['filename']+') -> ')==2 and 'ds_slot_08.deadspace2saved) -> ' not in opened
    assert m['sha256']==json.loads(read(D/'reload-08/case.json'))['sha256']
    m.pop('case')
    m.update(loaded_from='main-08',id_28ac=after[0x28ac:0x28bc].hex(),checksums={k:f'{c[k]:08x}'for k in keys},matches=4)
    (OUT/'new-save.json').write_text(json.dumps(m,indent=2,ensure_ascii=False),encoding='utf8')
    rows=[]
    for item in originals:
        key=item['case']
        f=R/'work/build/r32-saves/cases'/key/item['filename']
        assert sha(f)==item['sha256']
        marker=f.read_bytes()[0x28ac:0x28bc].hex() if item['chapter'] else ''
        tested={'main-02':'静止性能基准','main-04':'环视，未确认商店','main-08':'环视，未确认商店。空槽存读成功','main-15':'静止采样。同室工作台已进入 RIG 节点页'}
        rows.append(dict(case=key,chapter=item['title'],date=item['date'],id_28ac=marker,
                    previous='已载入实景' if marker else '通关档，识别新游戏+',
                    near=tested.get(key,'未测' if marker else '未进入新周目')))
    dump('stations.csv',rows)
    (OUT/'STATIONS.md').write_text("""# 近处交互与存档验证

使用 R32、游戏原目录与 Addons。只放入已核验的测试副本，不推进剧情。所有手机端本轮测试存档已核验清除。

| 档位 | 动作 | 结论与取证 |
|---|---|---|
| 主线 15，第 5 章 | 左转后在同一小房间分段靠近，打开工作台 | [工作台](device/main-15/benchui.jpg) 和 [RIG](device/main-15/rigpanel.jpg) 均可进入。生命值 200，空气 180，可见生命值增加 25 的节点选项。未确认升级，未消耗节点 |
| 主线 04，第 13 章 | 仅原地环视 | [政府区终端](device/shop-04/station.jpg) 和 [侧墙](device/shop-04/otherside.jpg) 附近未确认商店。未过门 |
| 主线 08，第 9 章 | 仅原地环视，返回存档终端视角 | 未确认商店。选 [空槽 SG001](device/shop-08/list.jpg) [新建存档](device/shop-08/savenew.jpg)，旧 SG008 未改 |
| 08 派生的新 01 槽 | 清场后只放新档，再冷启动读取 | [回到第 9 章同一终端](device/reload-08/reloaded.jpg)，[日志](device/reload-08/ds2.log) 两次打开目标档。[四项独立校验](new-save.json) 全过 |
| 主线 02，第 1 章 | 站在存档点完成性能对照 | [采样尾图](device/main-02/tail.jpg) |

新 SG001 为隔离测试生成，与原始 01 号档分开保管。新档 420,288 字节，用时 4:03:36，主线第 9 章普通难度，第 1 周目，位置相关的 16 字节字段与原 SG008 一致。保留在 [本机隔离目录](../../work/build/r32-near/phone-saves/shop-08/)。[新建日志](device/shop-08/ds2.log) 先查询空槽，再创建。未做商店交易或更换装备，未测试战斗。

[24 份样本的覆盖情况](stations.csv) 记录各档进度。id_28ac 是存档内原始字节，尚未将其解释为场景坐标。原有[读档报告](../r32-saves/READ-REPORT.md)与本次近处交互结果分列。
""",encoding='utf8')
 
def report(b,p):
    B0={v['run']:v for v in b}
    P={v['run']:v for v in p if v['phase']==-1}
    cycle=[v for v in p if v['run']=='p1-cycle']
    pace=[v for v in p if v['run']=='p2-smart']
    assert [v['mode'] for v in cycle]==[0,1,2,1,0]
    assert len(pace)==5 and all(v['mode']==1 for v in pace)
    assert P['p1-stock']['edge']==P['p1-fxaa']['fxaa']==1
    assert P['p1-stock']['fxaa']==P['p1-fxaa']['edge']==0
    assert all(v['errors']==0 and v.get('fallbacks',0)==0 for v in b+p)
    def fmt(x):return f"{x:.2f}" if x!='' else '—'
    def label(s):return s.replace('x','×')
    def link(d,kind='tail.jpg',name='图'):return f"[{name}](device/{d}/{kind})"
    def row(text,v):
        return f"| {text} | {label(v['buffer'])} | {v['fps']+1e-8:.2f} | {v['ms']:.2f} | {fmt(v['p95'])} | {v['rt_cpu']:.2f} | {v['draws']:.0f} | {link(v['run'])} · {link(v['run'],'logcat.txt','日志')} |"
    def tab(rows):
        a=['| 同机位测试 | 内部尺寸 | FPS | 均值 ms | P95 ms | 渲染 CPU ms | 绘制/帧 | 证据 |',
           '|---|---|---:|---:|---:|---:|---:|---|']
        return '\n'.join(a+[row(n,v) for n,v in rows])
    old=B0['main-02'];other=B0['main-15']
    rows=[('关闭边缘处理',P['p1-'+res])for res in ['540','720','1080']]
    rows+=[('原版边缘处理',P['p1-stock']),('Marker FXAA',P['p1-fxaa']),('智能宽屏',pace[0])]
    if 'p2-tablet' in P:rows.append(('4∶3 模拟',P['p2-tablet']))
    base=[('R32 · 主线 02',old),('R32 · 请求 540p 未生效',B0['res-540']),('R32 · 主线 15',other)]
    if 'clean-30' in B0:base.append(('新候选 · 主线 02',B0['clean-30']))
    ctab=['| 采样顺序 | FPS | 平均帧 ms | 映射或上传 CPU ms | 渲染 CPU ms | 游戏等帧 ms |',
        '|---|---:|---:|---:|---:|---:|']
    for i,v in enumerate(cycle):
        title=['原路径','去掉范围作废标志','改用 glBufferSubData','再次去掉标志','恢复原路径'][i]
        ctab.append(f"| {i+1} · {title} | {v['fps']:.2f} | {v['ms']:.2f} | {v['map_cpu']:.2f} | {v['rt_cpu']:.2f} | {fmt(v['game_wait'])} |")
    ptab=['| 顺序 | 目标间隔 ms | FPS | P95 ms | 渲染 CPU ms | 游戏线程 CPU ms |',
        '|---:|---:|---:|---:|---:|---:|']
    for i,v in enumerate(pace):
        ptab.append(f"| {i+1} | {(16.6667 if i%2 else 33.3333):.2f} | {v['fps']:.2f} | {v['p95']:.2f} | {v['rt_cpu']:.2f} | {fmt(v['game_cpu'])} |")
    def data(k):return next(x for x in csv.DictReader(read(OUT/'image-check.csv').lstrip('\ufeff').splitlines()) if x['run']==k)
    match=data('p2-smart')
    aa=P['p1-fxaa']['rt_cpu']-P['p1-720']['rt_cpu']
    dr=P['p1-1080']['rt_cpu']-P['p1-540']['rt_cpu']
    clean=B0['clean-30']
    assert clean['buffer']=='1584x720' and abs(clean['fps']-30)<.1
    check=read(D/'clean-30/ds2.log')
    assert 'NOOVERWRITE invalidate-range=0' in check and 'frame limit 30' in check and 'refresh=60' in check
    assert all('ExitProcess(4294967295)' in read(D/k/'logcat.txt') for k in ['p1-30','p1-30-repeat'])
    cand=json.loads(read(OUT/'candidate.json'))
    assert sha(R/'deliverables'/cand['apk'])==cand['sha256']
    ret=read(D/'RETURN.txt')
    assert all(k in ret for k in [base_apk,'empty saves; no trigger','isKeyguardShowing=false','no-game-pid','593bb27052ba5228c433310c70f8dfeaab61b8979a519a9374be8b94a6ef0dfb'])
    text=f"""# 安卓性能实测与智能分辨率

PJE110 · Adreno 740 · Android 15 · OpenGL ES 3.2 · 2026 年 12 月 15 日

**主线 02 的首要瓶颈是顶点缓冲区映射。** 旧版 720p 实测 {old['fps']:.1f} FPS。保留原分辨率，去掉一次多余的范围作废提示后，两段都达到 30 FPS。在智能宽屏下仅把游戏等待间隔减半，两段都接近 60 FPS。该结果限于同一存档点静止场景。

**R33 · 0.2.13-internal (15)**　[安装包](../../deliverables/{cand['apk']}) · [签名与哈希](candidate.json) · [实测包日志](device/clean-30/ds2.log) · [设备归还](device/RETURN.txt)

交付 APK 与可回退实测包的所有代码及资源相同，仅版本清单和签名记录不同。原游戏数据与 Addons 继续分开读取。未增加画质菜单，未带测试用 FXAA 或实验 60 帧。手机测完已恢复 R32。

## 分辨率与抗锯齿

本组统一使用优化后的缓冲区路径和原版计时。分辨率以 D3D9 实际创建的颜色缓冲为准。设备输出窗口始终为 2376×1080。

{tab(rows)}

- 540p 到 1080p 像素量变为四倍，渲染线程每帧 CPU 用时增加约 {dr:.2f} ms。游戏保持 30 FPS。屏幕分辨率不等于内部渲染尺寸。
- 720p 下，FXAA 相对关边缘处理的渲染线程 CPU 用时差为 {aa:+.2f} ms。该差值包含测量波动。帧率受限，未测 GPU 时间、能耗或持续发热，无法由此推算 GPU 开销。
- 三组 MSAA 都是 0。基准原版边缘处理和 FXAA 绘制计数均为 0。开启原版后每帧命中一次原边缘着色器。临时加载本地 Marker 的 3472 字节 FXAA 着色器后，每帧命中一次 FXAA，原边缘着色器为 0。[实际匹配日志](device/p1-fxaa/ds2.log) · [着色器校验](../../work/build/r32-near/bench/p1/shader-report.json)
- SMAA、SSAA、混合模式与各向异性过滤均未纳入本次着色器对照。各向异性过滤用于纹理采样。未用提高输出分辨率来冒充超采样。

## 拷贝热点

{tab(base)}

02 号档原路径每帧约 {old['draws']:.0f} 次绘制，游戏线程等帧 {old['game_wait']:.1f} ms。15 号档约 {other['draws']:.0f} 次绘制，游戏线程只等 {other['game_wait']:.1f} ms。两个机位的场景不同，只作瓶颈交叉检查。原 R32 请求 960×540 后实际仍创建 1280×720，所以将这轮作为旧版复测。

{chr(10).join(ctab)}

[五段原始帧](device/p1-cycle/frames.csv) · [完整分段统计](device/p1-cycle/stats.csv) · [线程采样](device/PERF.md) · [调用链](device/stack-02/memmove.txt) · [ARM64 调用点](map-site.txt)

第一次无栈采样中，渲染线程 75.69% 的样本落在内存拷贝。随后仅采该线程，322 个样本中 221 个落在 memmove，217 个经过 Adreno 驱动和 d3d_buffer_flush。对齐到 0xd49840 的调用目标是 glMapBufferRange。原路径每帧约 {cycle[0]['calls']:.0f} 次局部更新，合计只写 {cycle[0]['KiB']:.1f} KiB，涉及容量 1 MiB 的顶点缓冲。没有测出驱动内部实际复制的字节数。

新路径只调整 Adreno 上承诺不碰在用数据的 NOOVERWRITE 局部更新，保留写入、非同步映射和失败回退，移除 GL_MAP_INVALIDATE_RANGE_BIT。普通写入和 DISCARD 仍走各自原路径。各段映射失败回退计数均为 0。

## 游戏计时与显示刷新率

{chr(10).join(ptab)}

[游戏等待参数与逐帧日志](device/p2-smart/logcat.txt) · [五段全程统计](device/p2-smart/stats.csv)

虚拟显示器和 GLES 上限在本组均为 60。游戏原本每次等两个约 16.67 ms 周期。临时只在等待函数内把两个周期改成一个，反复切换后帧率随之变化。实验未验证剧情触发、物理、音画同步或长时间稳定性，交付件保留原有等待逻辑。

直接给旧路径设置 30 FPS 上限会一起改变虚拟显示器的刷新率。[首次](device/p1-30/logcat.txt)和[复核](device/p1-30-repeat/logcat.txt)都在 Direct3DCreate9 后报显卡不满足最低要求并退出。没有进入场景，不计作低帧率样本。

把虚拟刷新率固定为 60 Hz，再单独给 GLES 限制 30 FPS 后，[干净候选](device/clean-30/tail.jpg)进入同一终端。15.23 秒静止窗口内的三次完整记录均为 30 FPS。两次完整统计间隔合计 {clean['intervals']} 帧，渲染线程 CPU 每帧 {clean['rt_cpu']:.1f} ms，游戏等帧 {clean['game_wait']:.1f} ms。R33 日常启动沿用宿主上限 60 和原游戏等待逻辑。30 FPS 的显式限帧是本次回归条件，临时参数已还原。

## 启动时适配屏幕

原 R32 按 16∶9 居中，2376×1080 的屏幕上两侧各留 228 像素。新策略在首次创建游戏画面前读取实际窗口，按 4∶3 到 20∶9 的范围计算偶数宽高。常规短边上限 720，较小窗口可缩至 480。范围外的屏幕居中留边。运行中不随瞬时帧率反复调整。手机实测为 1584×720，保留画面比例，横向视野增加。对比 900×409 采样图，存档终端附近 {match['n']} 个匹配点的横纵比例分别为 {match['sx']} 和 {match['sy']}，位移中位数 {match['median_px']} 像素。这只验证该机位的固定景物。

[宽屏标题](device/p2-smart/title.jpg) · [主菜单](device/p2-smart/main.jpg) · [单人菜单](device/p2-smart/single.jpg) · [宽屏实景](device/p2-smart/tail.jpg) · [匹配数据](image-check.csv)

[4∶3 画面](device/p2-tablet/tail.jpg)采用同一安卓设备的虚拟窗口输入，画面在实体手机上居中显示。菜单完整，视野变窄、角色靠左。匹配 {data('p2-tablet')['n']} 个固定点，横纵缩放约 {data('p2-tablet')['sx']} 和 {data('p2-tablet')['sy']}。未测实体平板的触控布局、异形屏遮挡、剧情字幕或过场。其余尺寸仅做[几何计算](geometry.csv)。iOS I1 现有代码使用 1280×720 虚拟尺寸，呈现上限 30 FPS，虚拟显示器 60 Hz。未重编或操作 iPhone。[原策略几何对照](letterbox.csv)

## 数据范围与复核

仅用隔离存档副本，读取原游戏目录和 Addons。主线 02 第 1 章作为固定机位，15 为第 5 章独立对照。读档稳定后开始采样，窗口内无截图或输入。本表统计应用的呈现帧间隔。系统合成后的实际显示帧数未单独采样。

- 常规探针按连续呈现时间计帧，去掉跨越窗口起点的首个间隔。五段试验每段 12 秒，去掉前 2 秒和跨边界的间隔。P95 取最近秩。游戏线程 CPU 和等帧时间只用完全落在采样段内的统计桶。各线程会并行，耗时不能相加。
- 无探针版本按日志帧号差除以对应时长。慢帧记录不连续时不填 P95。渲染 CPU、等帧等按完整日志桶加权。短测只代表此机、此场景和温度范围。
- [原版与交付代码](baseline.csv) · [分段明细](probe.csv) · [工作台与新档复读](STATIONS.md) · [原档覆盖](stations.csv) · [复算脚本](../../work/tests/r32_near_report.py)
"""
    return text

def web(text):
    from markdown import markdown
    body=markdown(text,extensions=['tables'])
    style="""
    :root{font:16px/1.7 'Segoe UI','Microsoft YaHei UI',sans-serif;color:#192831;background:#f4f6f5;font-variant-numeric:tabular-nums}
    *{box-sizing:border-box}main{max-width:1110px;margin:0 auto;padding:32px 4vw 64px}a{color:#00676e;text-underline-offset:4px}
    h1,h2{line-height:1.3;letter-spacing:-.02em}h1{font-size:clamp(28px,4vw,42px);margin:22px 0 6px}
    h2{margin-top:48px;border-top:1px solid #bccac8;padding-top:22px;font-size:24px}p,li{max-width:940px}
    h1+p{color:#42606c;font-size:.93rem;margin:0 0 24px}li{margin-bottom:12px}strong{color:#005963}
    .scroll{overflow:auto;margin:18px 0}table{width:100%;background:white;border-collapse:collapse;white-space:nowrap;font-size:.93rem}
    th,td{padding:11px 13px;text-align:left;border-bottom:1px solid #dce3e4}
    th{background:#15343f;color:#e5f6f4;font-weight:600}td:nth-child(3){color:#006660;font-weight:700}
    tbody tr:hover td{background:#e4f1ee}
    .head{font:650 .84rem 'Segoe UI',sans-serif;color:#286164;letter-spacing:.14em;display:flex;flex-wrap:wrap;gap:16px;align-items:center}
    .head a{letter-spacing:0;font-weight:500}.head span{margin-right:auto}
    .compare{background:#0e222d;padding:16px;border-radius:10px;color:#c6e0df}
    .compare section{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:14px}
    button{border:1px solid #46616a;background:none;border-radius:5px;padding:8px 14px;color:#dbedec;font:inherit;cursor:pointer}
    button[aria-pressed=true]{background:#9de4d9;color:#112d33;border-color:#9de4d9}
    .compare img{display:block;width:100%;aspect-ratio:900/409;object-fit:contain;background:black}
    .compare p{font-size:.93rem;margin:12px 0 2px}.compare a{color:#b1e5da}
    .bars{display:grid;gap:12px;padding:18px 0}.bar{display:grid;grid-template-columns:105px 1fr 78px;align-items:center;gap:12px;font-size:.94rem}
    .track{background:#dce6e4;overflow:hidden;border-radius:4px}.bar i{display:block;background:#0b746e;height:15px}.bar:last-child i{background:#956a27}
    .bar b{text-align:right}
    @media(max-width:610px){main{padding:20px 3px}body{font-size:15px}button{font-size:.88rem;padding:7px 10px}.compare{padding:9px}}
    @media print{.head,button{display:none}td,th{padding:5px 6px}table{font-size:10pt}.compare{max-width:640px;break-inside:avoid}}
    """
    panel="""<div class="compare"><section aria-label="机位截图">
    <button data-run="p1-720" aria-pressed="false">16∶9</button>
    <button data-run="p2-smart" aria-pressed="true">手机宽屏</button>
    <button data-run="p2-tablet" aria-pressed="false">4∶3 模拟</button>
    </section><a id="open" href="device/p2-smart/tail.jpg"><img id="pic" alt="同一终端的三种画幅" src="device/p2-smart/tail.jpg"></a>
    <p id="caption" aria-live="polite">1584×720 · 手机宽屏。左右可见区域增加，触控层仍覆盖整屏。</p></div>"""
    script="""const caps={'p1-720':'1280×720 · 游戏居中。两侧各留 228 个物理像素。','p2-smart':'1584×720 · 手机宽屏。左右可见区域增加，触控层仍覆盖整屏。','p2-tablet':'960×720 · 在原手机上模拟 4∶3。角色靠左，两侧有等宽黑边。'};
    const btns=document.querySelectorAll('button[data-run]');
    btns.forEach(b=>b.onclick=()=>{const key=b.dataset.run;const url='device/'+key+'/tail.jpg';btns.forEach(t=>t.setAttribute('aria-pressed',t===b?'true':'false'));document.querySelector('#pic').src=url;document.querySelector('#open').href=url;document.querySelector('#caption').textContent=caps[key]});"""
    bars='<div class="bars" aria-label="同一存档点的帧率">'
    source=list(csv.DictReader(read(OUT/'probe.csv').lstrip('\ufeff').splitlines()))+list(csv.DictReader(read(OUT/'baseline.csv').lstrip('\ufeff').splitlines()))
    for title,key,step in [('原版 720p','main-02',''),('优化 720p','p1-720','-1'),('智能宽屏','clean-30',''),('宽屏计时实验','p2-smart','1')]:
        fps=float(next(r['fps']for r in source if r['run']==key and r.get('phase','')==step))
        bars+=f'<div class="bar"><span>{title}</span><div class="track"><i style="width:{fps/60*100:.2f}%"></i></div><b>{fps:.1f} FPS</b></div>'
    bars+='</div>'
    body=body.replace('<h2>分辨率与抗锯齿</h2>',bars+panel+'<h2>分辨率与抗锯齿</h2>')
    body=body.replace('<table>','<div class="scroll"><table>').replace('</table>','</table></div>')
    head='<div class="head"><span>DS2 &nbsp; / &nbsp; ANDROID &nbsp; 32 → 33</span><a href="probe.csv">明细 CSV</a><a href="MATRIX.md">报告原文</a><a href="STATIONS.md">存档与工作台</a></div>'
    return f'<!DOCTYPE html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>DS2 安卓实测 · 画幅与帧率</title><style>{style}</style><main>{head}{body}</main><script>{script}</script></html>'
if __name__=='__main__':
    stations()
    profile()
    b,p=measure()
    text=report(b,p)
    (OUT/'MATRIX.md').write_text(text,encoding='utf8')
    (OUT/'index.html').write_text(web(text),encoding='utf8')
