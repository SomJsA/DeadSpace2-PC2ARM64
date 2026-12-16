"""R34. Shared launcher schema, native option order and local, unmodified notices."""
from pathlib import Path
import hashlib,json,shutil,struct
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
ASSETS=HERE/'assets'
BUILD=ROOT/'work/build/r41'
EV=ROOT/'evidence/r41'
items=[]
binary={0:'关',1:'开'}
def add(key,title,section,options=binary,default=1,note='',game='',kind='bool',marker=False,quick=False):
    assert default in options and not any(i['id']==key for i in items)
    items.append(dict(id=key,title=title,section=section,values=list(options),labels=list(options.values()),
                      default=default,note=note,game=game,kind=kind,marker=marker,quick=quick))
add('mode','操作方式','操控',{3:'SomJs小巧思',0:'灵活切换',1:'智能滑动',2:'双摇杆'},3,'轻点 RIG 展开背包、指路、暂停和换枪。向内拖动快速选槽，长按起降。左上箭头上划出拳、下划踩踏。',quick=True)
add('resolution','分辨率','显示',{0:'原生 1∶1',540:'智能 540p',720:'智能 720p',900:'智能 900p',1080:'智能 1080p'},720,'原生匹配应用窗口。智能按屏幕比例适配，数字为基础短边上限。',quick=True)
add('fps','帧率','显示',{30:'30 FPS',45:'45 FPS',60:'60 FPS',90:'90 FPS（实验）',120:'120 FPS（实验）'},30,
    '90 / 120 帧为实验档。超出屏幕能力会降档，实际帧率受温度、系统与画质影响。',quick=True,marker=True)
add('autoRefresh','自动匹配刷新率','显示',note='仅游戏窗口生效。优先匹配整数倍，45 帧优先请求 90 Hz。关闭后由系统选择。',marker=True)
add('vsync','垂直同步','显示',note='建议开启。关闭时请求取消 EGL 同步等待，仍保留限帧。系统合成与驱动可能继续同步。',marker=True)
add('fxaa','抗锯齿','显示',{0:'关',1:'FXAA',2:'SMAA 1×'},1,'FXAA 更柔和，SMAA 1× 侧重斜边。超采样与锐化在全部设置项的显示组。',game='QualityOptions.EdgeAA',marker=True,quick=True)
add('af','各向异性过滤','显示',{0:'游戏默认',2:'2×',4:'4×',8:'8×',16:'16×'},0,'改善斜视地面与墙面的纹理清晰度，倍率受设备支持限制。',marker=True)
for k,label in [('Shadows','阴影'),('ShaderQuality','着色质量')]:
    add(k,label,'图像细节',{0:'低',1:'高'},game='QualityOptions.'+k,kind='int')
for k,label in [('HighLightQuality','高质量光照'),('Decals','表面贴花'),('Bloom','泛光'),('Glow','发光'),('DoF','景深'),('Blur','画面模糊'),('ActorMotionBlur','角色动态模糊'),('Distortion','扭曲效果'),('Flare','镜头光晕'),('ManipColor','色彩处理')]:
    add(k,label,'图像细节',game='QualityOptions.'+k)
add('subtitles','字幕','声音与字幕',game='Audio.Subtitles')
pct={v:f'{v}%' for v in range(0,101,10)}
for key,name in [('MusicVol','音乐'),('SFXVol','音效'),('VoiceVol','语音')]:
    add(key,name,'声音与字幕',pct,100,game='Audio.'+key,kind='pct')
add('sensitivity','滑动视角灵敏度','操控',{v:f'{v}%' for v in [50,75,100,125,150,175,200]},100,'只调节智能滑动的右半屏视角。')
add('opacity','屏幕按键不透明度','操控',{v:f'{v}%' for v in [25,40,55,70,85,100]},100)
add('invertX','反转水平视角','操控',default=0,game='Control.InvertX')
add('invertY','反转垂直视角','操控',default=0,game='Control.InvertY')
add('assist','辅助瞄准','操控',game='Control.AimAssistEnabled')
add('history','摇杆输入历史修正','补丁选项',note='改善摇杆回中后的输入残留。',marker=True)
add('abxy','交换 ABXY 按键','补丁选项',default=0,note='同步交换虚拟按键的位置和触发动作。',marker=True)
add('skip','跳过片头标志','补丁选项',default=0,note='跳过开场标志影片，保留剧情过场。',marker=True)
add('supersample','超采样倍率','显示',{100:'关',125:'1.25×',150:'1.5×',200:'2×'},100,
    '在选定分辨率上提高渲染宽高后缩回。2× 需要四倍像素，显存和耗电增加。过大时自动降低倍率。',marker=True)
add('sharpen','画面锐化','显示',{0:'关',25:'轻度',50:'中等',75:'强'},0,
    '增强游戏画面中的纹理与细线。建议从轻度开始，过强可能突出锯齿。')
add('fontScale','字幕字号','声音与字幕',{0:'原版限制',100:'随分辨率 · 1×',110:'随分辨率 · 1.1×',125:'随分辨率 · 1.25×',150:'随分辨率 · 1.5×',175:'随分辨率 · 1.75×'},100,'Marker Patch 字幕缩放。「随分辨率」解除原版字号上限。放大字幕可能导致中文字幕额外分段显示，长句也可能换行或超出边界。',marker=True)
order=['操控','显示','图像细节','声音与字幕','补丁选项']
intro='本软件依赖玩家自备的《死亡空间 2》PC 游戏数据。运行时使用 ARM64 静态重编译和 OpenGL ES 3，无需 JIT。'
patch='本软件集成了 Wemino / MarkerPatch 的 FXAA 和 SMAA 1× 着色器及查找表，移植了 FontScaling 字幕缩放，并移植了部分图像和输入修正。参考 VSyncRefreshRateFix 校正游戏帧间隔，安卓端负责限帧、屏幕刷新率和垂直同步。超采样和锐化由安卓端实现。Logo 来自原项目。无需安装 Windows 插件，启动器选项优先于 MarkerPatch.ini。'
parts=['Marker Patch  ·  Wemino\nFXAA、SMAA、FontScaling、VSyncRefreshRateFix 与其他补丁功能参考，随附项目许可文本。\ngithub.com/Wemino/MarkerPatch',
       'Plastiquewind  ·  移植工具链\nx86-recomp-lifter 离线重编译，android-win32-d3d9-host 提供 Win32 / D3D9 兼容层。宿主源自 phys-winner 的移植工作。GPL-3.0-or-later。',
       '渲染与运行库\nMojoShader 负责着色器转换，使用 zlib 许可。dlmalloc 负责内存分配，使用 MIT-0 许可。包含 FSR 1 相关代码与 MIT 许可声明。',
       '内容与存档\n本体使用 DAT 与 movies/en。汉化和 Severed 需另备对应数据。软件不提供原版游戏资源包。游戏名称和标识归各自权利人所有。本项目为非官方移植。']
def manifest():
    return dict(version=39,items=items,groups=order,intro=intro,patch=patch,parts=parts,
      ios='iOS 15 或更高版本 · ARM64 · OpenGL ES 3 · AudioQueue。此包按 LiveContainer 文稿目录适配。',
      android='Android 10 或更高版本 · ARM64 · OpenGL ES 3 · AAudio。')
def resources():
    ASSETS.mkdir(exist_ok=True)
    logo=(ASSETS/'MarkerPatch_Logo.png').read_bytes()
    assert hashlib.sha256(logo).hexdigest()=='08f60f674d1445bb6b8b2c8095b24e59f4cfaba009da65814ddd89d427a08dc6'
    (ASSETS/'ds2-settings.json').write_text(json.dumps(manifest(),ensure_ascii=False,indent=1),encoding='utf8')
    src=ROOT/'ext/android-win32-d3d9-host'
    notices=[('MarkerPatch',ASSETS/'MarkerPatch-LICENSE.txt'),('Host',src/'LICENSE'),
       ('MojoShader',src/'reference/mojoshader/LICENSE.txt'),('FSR 1',src/'reference/fsr1/FSR1-MIT.txt')]
    text='\n\n'.join(k+'\n\n'+p.read_text(encoding='utf8',errors='replace') for k,p in notices)
    alloc=(src/'reference/dlmalloc/malloc.c').read_text(encoding='utf8',errors='replace')
    text+='\n\ndlmalloc\n'+alloc[:alloc.index('*/')+2]
    (ASSETS/'Notices.txt').write_text(text+'\n\nSMAA 1x · Jimenez et al.\n'+(HERE/'SMAA-license.txt').read_text('utf8'),encoding='utf8')
def header():
    fields=['mode','resolution','fps','fxaa','af','history','skip','abxy']
    result=['#pragma once',f'#define R34_N {len(items)}']
    result+=[f'#define R34_{it["id"]} {i}' for i,it in enumerate(items)]
    result+=['static const int r34_default[R34_N]={'+','.join(str(it['default'])for it in items)+'};',
       'static const int r34_choices[R34_N][13]={']
    for it in items:
        assert len(it['values'])<=12 and min(it['values'])>=0
        result.append('{'+','.join(map(str,it['values']))+',-1},')
    result+=['};','static const struct r34_setting {const char *key;int pos,kind;} r34_keys[]={']
    for i,it in enumerate(items):
        if it['game']:result.append('{"%s",%d,%d},'%(it['game'],i,{'bool':0,'int':1,'pct':2}[it['kind']]))
    result+=['{NULL,0,0}};','static const int r34_quality[]={'+','.join('R34_'+k for k in [
        'Bloom','Glow','DoF','fxaa','Blur','ManipColor','ActorMotionBlur','Flare','Distortion','HighLightQuality','Decals','ShaderQuality','Shadows'])+'};']
    return '\n'.join(result)+'\n'
if __name__=='__main__':
    resources()
    print(len(items),len(header()))
