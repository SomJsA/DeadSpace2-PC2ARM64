"""Stage a clean Android-only delta on the immutable R34 / I2 baseline."""
from pathlib import Path
import shutil,sys,hashlib
from extract import M,ROOT
HERE=Path(__file__).resolve().parent
BASE=ROOT/'work/r34'
def sub(src,a,b):
    assert src.count(a)==1,(a,src.count(a))
    return src.replace(a,b)
def stage(name,raw):
    t=HERE/name
    if not t.exists() or t.read_bytes()!=raw.encode('utf8'):t.write_bytes(raw.encode('utf8'))
def old(name):return (BASE/name).read_text('utf8')
def prepare():
    (HERE/'assets').mkdir(exist_ok=True)
    for name in ['MarkerPatch_Logo.png','MarkerPatch-LICENSE.txt']:
        shutil.copyfile(BASE/'assets'/name,HERE/'assets'/name)
    src=old('settings.py').replace("work/build/r34","work/build/r36").replace('evidence/r34','evidence/r36').replace('version=34','version=36')
    src=sub(src,"{0:'关',1:'FXAA'}","{0:'关',1:'FXAA',2:'SMAA 1×'}")
    src=sub(src,'使用 Marker Patch 的 FXAA 平滑画面边缘。','FXAA 更柔和，SMAA 1× 侧重斜边。超采样与锐化在全部设置项的显示组。')
    src=sub(src,'原生匹配应用窗口。智能按屏幕比例适配，数字是渲染短边上限。','原生匹配应用窗口。智能按屏幕比例适配，数字为基础短边上限。')
    src=sub(src,"order=[",'''add('supersample','超采样倍率','显示',{100:'关',125:'1.25×',150:'1.5×',200:'2×'},100,
    '在选定分辨率上提高渲染宽高后缩回。2× 需要四倍像素，显存和耗电增加。过大时自动降低倍率。',marker=True)
add('sharpen','画面锐化','显示',{0:'关',25:'轻度',50:'中等',75:'强'},0,
    '增强游戏画面中的纹理与细线。建议从轻度开始，过强可能突出锯齿。')
order=[''')
    src=src.replace('的 FXAA 着色器，并移植了部分图像和输入修正。','的 FXAA 和 SMAA 1× 着色器及查找表，并移植了部分图像和输入修正。超采样和锐化由安卓端实现。')
    src=src.replace('FXAA 与补丁功能参考','FXAA、SMAA 与补丁功能参考')
    src=sub(src,"(ASSETS/'Notices.txt').write_text(text,encoding='utf8')","(ASSETS/'Notices.txt').write_text(text+'\\n\\nSMAA 1x · Jimenez et al.\\n'+(HERE/'SMAA-license.txt').read_text('utf8'),encoding='utf8')")
    stage('SMAA-license.txt',(M/'SMAAShaders.hpp').read_text('utf8').split('/**',1)[1].split('*/',1)[0].replace('\n * ','\n').replace('\n *','\n').strip()+'\n')
    stage('settings.py',src)
    src=old('LauncherSettings.java').replace('0.2.14','0.2.15')
    src=sub(src,'        summary.setText(s);','''        if(value("supersample")>100)for(Field f:items)if(f.id.equals("supersample"))s.append("  ·  超采样 ").append(f.label());
        if(value("sharpen")>0)for(Field f:items)if(f.id.equals("sharpen"))s.append("  ·  ").append(f.label()).append("锐化");
        summary.setText(s);''')
    stage('LauncherSettings.java',src)
    src=old('profile.inc')
    src=sub(src,'int r34_start(int sw,int sh){','#include "scale.inc"\nint r34_start(int sw,int sh){')
    src=sub(src,'    r34_w=plan.w;r34_h=plan.h;','    r34_w=plan.w;r34_h=plan.h;\n    r36_select();')
    stage('profile.inc',src)
    src=old('port.py')
    src=src[:src.index('def apple(label):')]+src[src.index('def android_native(label):'):src.index('def patch_apple(ios,src):')]
    src=sub(src,'    return files,extra','''    from shaders import shaders
    extra['scale.inc']=(HERE/'scale.inc').read_bytes()
    extra['r36_post.inc']=(HERE/'post.inc').read_bytes()
    extra['r36_smaa.inc']=shaders()
    f=H/'d3d9_gl.c'
    s=files[f]
    a='static void gl_device_destroy(void)\\n{'
    s=v.change(s,a,'#include "r36_post.inc"\\n'+a+'\\n    r36_free();')
    a='        glBlitFramebuffer(0, 0, (GLint)bb->width, (GLint)bb->height, dx, dy + dh, dx + dw, dy, GL_COLOR_BUFFER_BIT, exact?GL_NEAREST:GL_LINEAR);'
    s=v.change(s,a,'        if(!r36_present(bb,dx,dy,dw,dh))\\n    '+a)
    files[f]=s
    return files,extra''')
    stage('port.py',src)
    src=old('pack.py').replace('manifest stays at 14','manifest stays at 16').replace('0.2.14','0.2.15').replace('0.2.12-internal','0.2.14-internal').replace('vc=14 if trial else 16','vc=16 if trial else 17')
    stage('pack.py',src)
if __name__=='__main__':prepare()
