"""Standalone tester leaflet. Local packaging only."""
from pathlib import Path
import hashlib, sys, zipfile, json, re
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor as C
base=Path(__file__).resolve().parent
out=base/'output/pdf'
out.mkdir(exist_ok=True,parents=True)
temp=base/'tmp/pdfs'
temp.mkdir(parents=True,exist_ok=True)
name='DS2-Android-0.2.20-Guide'
font=Path('C:/Windows/Fonts')
for f,n in [('R','HarmonyOS_Sans_SC_Regular.ttf'),('B','HarmonyOS_Sans_SC_Bold.ttf'),('M','consola.ttf')]:
    pdfmetrics.registerFont(TTFont(f,str(font/n)))
W,H=440,778
pdf=canvas.Canvas(str(out/(name+'.pdf')),pagesize=(W,H),pageCompression=1,invariant=1)
pdf.setAuthor('DS2 Android')
pdf.setTitle('死亡空间 2 | 安卓测试安装指南 | 0.2.20')
pdf.setSubject('安装、导入、启动与反馈')
navy='#0A2131'
ink='#102F40'
text='#203F50'
mute='#416272'
teal='#006D68'
mint='#70E7D7'
white='#FFFFFF'
pale='#E5F5F2'
line='#CDDBDC'
orange='#984212'
perms='https://support.google.com/pixelphone/answer/7391672?hl=zh-Hans'
def rect(x,y,w,h,color):
    pdf.setFillColor(C(color))
    pdf.rect(x,H-y-h,w,h,fill=1,stroke=0)
def rule(y):rect(24,y,392,0.8,line)
def t(x,y,label,sz=14.5,style='R',color=text,end=416,align=False):
    assert '\n' not in label
    width=pdfmetrics.stringWidth(label,style,sz)
    if align:x-=width
    if x+width>end+.5 or x<0:raise ValueError((label,x,width,end))
    assert not (set(map(ord,label))-pdfmetrics.getFont(style).face.charWidths.keys()),label
    pdf.setFont(style,sz)
    pdf.setFillColor(C(color))
    pdf.drawString(x,H-y,label)
def copy(y,*lines,x=24,size=14.5,lead=22,color=text):
    for i,s in enumerate(lines):t(x,y+i*lead,s,size,color=color)
def header(n,title,sub):
    rect(0,0,W,H,white)
    rect(0,0,W,119,navy)
    rect(24,22,6,12,mint)
    rect(33,18,6,16,mint)
    rect(42,14,6,20,mint)
    t(58,31,'DS2   /   ANDROID',12,'M',mint)
    t(416,31,'内部测试     0.2.20    (22)',11.5,'B','#D9EBEF',align=True)
    t(24,73,title,27.5,'B',white)
    t(25,100,sub,13.5,'R','#C2E0E7')
    pdf.bookmarkPage('p'+str(n))
    pdf.addOutlineEntry(title,'p'+str(n),level=0)
    rule(734)
    t(24,757,'死亡空间 2    /    安卓安装指南',11,'B',mute)
    t(416,757,'0'+str(n)+'    /    04',12,'M',teal,align=True)
def step(y,n,head,*lines):
    rect(24,y-19,27,26,teal)
    t(30,y,str(n).zfill(2),13.2,'M',white)
    t(64,y+1,head,17,'B',ink)
    copy(y+27,*lines,x=64,size=14.2,lead=21.5)
def heading(y,s):
    rect(24,y-14.5,4,17,teal)
    t(37,y,s,17.5,'B',ink)
def band(y,h):
    rect(24,y,392,h,pale)
    rect(24,y,3,h,teal)
def ref(x,y,s,dest):
    t(x,y,s,12,'B',teal)
    a=pdfmetrics.stringWidth(s,'B',12)
    pdf.linkRect('',dest,(x,H-y-3,x+a,H-y+13),relative=0,thickness=0)
def finish():pdf.showPage()
header(1,'从安装到标题画面','准备好手机、电脑和自己的 PC 版游戏文件。')
band(139,82)
t(38,163,'Android 10 或更新版本   /   ARM64   /   OpenGL ES 3.0',13.6,'B',teal)
copy(186,'APK 约 43 MB，不含游戏数据。用 Wi-Fi 导入时，','建议手机预留至少 16 GB。仅供受邀测试。',x=38,size=14,lead=21)
step(259,1,'在手机上安装 APK',
     '先解压再打开 .apk。确认来源后按系统提示安装，',
     '如需临时授权，安装后可关闭。旧版可直接覆盖，',
     '不要卸载或清除数据。续传方法见第 3 页。')
rule(349)
step(382,2,'打开「死亡空间2 安卓候选」',
     '让手机和电脑连到同一个可信局域网。在手机上',
     '点「Wi-Fi 导入」。首次会直接进入完整导入。',
     '保留此页面，不要分享屏幕上的临时网址。')
rule(472)
step(505,3,'在电脑浏览器里选文件夹',
     '用 Edge 或 Chrome 输入手机显示的完整网址。',
     '选中同时含 DAT 文件和 movies 的游戏根目录，',
     '点「上传 / 续传」，保持网页和启动器打开。')
rule(595)
step(628,4,'回到手机，点「停止 Wi-Fi」',
     '等网页显示「导入完成」再点。启动器显示',
     '「可启动 · DS2」后，点「启动游戏」。之后可',
     '离线启动，无需再次上传。')
ref(24,723,'选目录或仅用手机导入  ›  第 2 页','p2')
u='系统安装权限说明 ↗'
t(416,723,u,11.5,'R',teal,align=True)
pdf.linkURL(perms,(298,H-728,416,H-710),relative=0,thickness=0)
finish()

header(2,'选对游戏文件夹','从下面三种情况中选一种，完整数据只需导入一次。')
heading(153,'目录里要有什么？')
copy(181,'打开所选文件夹，应直接看到下面六个 DAT 文件和','movies 文件夹。请保留 en 里的全部 VP6 影片。')
rect(24,220,392,118,navy)
t(40,242,'PC 游戏根目录',12.6,'B',mint)
t(40,269,'DS2DAT0.DAT    DS2DAT1.DAT    DS2DAT6.DAT',14,'M',white)
t(40,291,'DS2DAT7.DAT    DS2DAT8.DAT    DS2DAT9.DAT',14,'M',white)
t(40,319,'movies/en/vt_01_01.vp6',14,'M',mint)
t(225,319,'及同目录的其他影片',13,'R',white)
heading(374,'电脑上已装好本体、汉化或 DLC')
copy(400,'直接选处理好的游戏根目录。完整导入会一并读取','可识别的 2、3 号包和 MarkerPatch.ini。Severed','支持仍在测试，无需另传 .marker 文件或安装器。')
rule(464)
heading(494,'游戏文件已经在手机上')
copy(520,'把解压后的文件放进可选择的子目录，例如','Documents/DS2-PC。点「选择目录读取」，选择该','文件夹并授权，再点「导入到本机」。仅校验无法启动。','导入会复制一份数据，记得预留第二份的空间。')
rule(605)
heading(635,'手机已有本体，后来才装补丁')
copy(661,'点「Wi-Fi 导入」后选「仅补丁」，从电脑一次传齐','需要的 0、2、3 号包及配置。完成后点「停止 Wi-Fi」，','确认「加载独立补丁 files/Addons」已勾选。')
finish()

header(3,'传到一半，怎么继续？','从 0.2.20 开始，电脑和手机都能看到进度。')
band(139,82)
t(38,163,'旧版卡在 1/71，先覆盖安装 0.2.20',15,'B',teal)
copy(186,'已完整导入的数据和个人存档可继续使用。旧版没有','记录分块进度，未完成的那次需要从头传。',x=38,size=14,lead=21)
step(263,1,'先看进度条和已确认的数据量',
     '1/71 表示正在发送第一个文件。文件可能超过',
     '2 GB。下方显示当前文件的发送进度，上方显示',
     '手机校验通过的总量，每块最多 8 MiB。')
rule(353)
step(388,2,'网页还开着',
     '短暂断网会自动重试。也可以点「暂停」，再点',
     '「继续上传」。传输很慢时，先看手机端收到的',
     '字节数是否在增加，不要反复刷新。')
rule(478)
step(513,3,'网页关了或手机重启了',
     '在手机上再次点「Wi-Fi 导入」，选同一模式。',
     '电脑打开新网址，选回原文件夹，点「上传 / 续传」。',
     '校验已传内容可能需要一些时间，请等待完成。')
rect(24,618,392,90,'#FFF2E5')
t(37,641,'换目录前，先核对文件',14.5,'B',orange)
copy(665,'文件变化时，程序会保留断点并提示。确实要换一套数据，','先暂停，再在手机上点「清除断点」。此操作会丢弃该模式','未完成的副本，已导入的游戏和存档保留。',x=37,size=12.8,lead=18)
finish()

header(4,'启动检查与反馈','先用默认设置确认能进入标题画面，再逐项调整画质。')
heading(154,'第一次启动')
band(175,47)
t(37,204,'智能 720p     /     30 FPS     /     FXAA     /     超采样关',14.4,'B',teal)
copy(249,'在启动器的「游戏设置」中修改后点「保存」，下次启动','生效。左半屏控制移动，右半屏滑动调整视角。更多手势','见「游戏设置」里的「小巧思操作说明」。')
copy(327,'放大字幕可能导致中文字幕额外分段显示。可在','「Marker Patch」→「声音与字幕」里调小「字幕字号」。',size=14,color=mute)
rule(370)
heading(403,'卡在哪一步？')
def q(y,a,b,c):
    t(24,y,a,14,'B',teal,end=121)
    copy(y,b,c,x=123,size=13.8,lead=20)
q(434,'装不上','确认是 ARM64 手机。若签名冲突或出现','安全警告，请截图反馈，先别卸载或清数据。')
q(491,'网址打不开','确认两台设备在同一局域网，使用当前页面','的完整网址。也可改用第 2 页的手机导入。')
q(548,'数据不完整','核对目录层级、六个 DAT 和开场影片。','「自检通过 4/4」只代表程序自检通过。')
q(605,'启动后退出','电量不高于 5% 或电池温度达到 45°C 时','游戏会停止。待电量和温度恢复后再试。')
rect(24,649,392,71,'#FFF2E5')
t(37,671,'反馈给邀请人',14,'B',orange)
copy(692,'请附机型、Android 版本、数据来源、卡住的步骤和截图。','发图前遮住临时网址和个人信息。新测试请用空存档槽。',x=37,size=12.7,lead=18)
finish()
pdf.save()
print('Built PDF', (out/(name+'.pdf')).stat().st_size)
