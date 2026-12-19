"""Make and verify the tester archives from the verified Android R57 and iOS I6 installers."""
from pathlib import Path
import plistlib
import hashlib
import sys
import zipfile

def sha(data):
    return hashlib.sha256(data).hexdigest()

SPECS = (
    dict(platform="Android", kit="DS2-Android-R57-I6Guide-Tester.zip", version="Android R57 0.2.57 (59)",
         apk="DS2Game-arm64-0.2.57.apk",
         digest="9a04b7bed6e36fa535b183b04cbac4b1967cb0420a6cf322a029afda1f28434a",
         size=43177029,
         instructions="打开 APK，已有同签版直接更新。用启动器导入自己的 PC 游戏文件，已有数据可继续用。\n重点按指南测试待机换弹、起飞后收起 RIG、交互键长按起降。若闪退，记下时间后在启动器导出相应诊断包。\n",
         environment="设备型号 / Android 版本 / 控制方案 / 使用实体手柄（型号）\n"),
    dict(platform="iOS", kit="DS2-iOS-I6-Touch-Tester.zip", version="iOS I6 0.2.27 (8)",
         apk="DS2Game-arm64-iOS-0.2.27-I6-LC.ipa",
         instructions="从 LiveContainer 的 + 菜单导入整件 IPA。升级时选原 io.github.ds2port.ios.lc.app。用免 JIT 方式启动。\n接着在游戏设置选 SomJs 或 DV 小巧思，保存并进游戏。优先测试射击、待机换弹、RIG、无重力和就近设施。\n",
         environment="设备型号 / iOS 版本 / LiveContainer 版本 / 触屏方案 / 是否连接手柄\n"),
)

def pack(installers, guide, out):
    page=guide.read_bytes()
    out.mkdir(parents=True)
    (out/guide.name).write_bytes(page)
    for original in SPECS:
        spec=dict(original)
        name=spec["apk"]
        binary=(installers/name).read_bytes()
        if spec["platform"]=="iOS":
            with zipfile.ZipFile(installers/name) as z:
                p=plistlib.loads(z.read("Payload/DS2Game.app/Info.plist"))
                assert tuple(p[k] for k in ("CFBundleIdentifier","CFBundleShortVersionString","CFBundleVersion"))==("io.github.ds2port.ios.lc","0.2.27","8")
            spec["digest"],spec["size"]=sys.argv[4],int(sys.argv[5])
        assert len(binary)==spec["size"] and sha(binary)==spec["digest"],name
        with zipfile.ZipFile(installers/name) as src:
            assert src.testzip() is None
        opening=(spec["version"]+"\n\n先打开 "+guide.name+"。浏览器打开后按对应平台的步骤做。\n"
                 +spec["instructions"]+"\n测试包含对应平台的安装包和反馈模板。文件 SHA-256 见 SHA256SUMS.txt。\n")
        feedback=(spec["version"]+"\n\n"+spec["environment"]+
                  "游戏数据语言 / 是否使用 Severed 或 Marker Patch\n章节、场景或存档位置\n发生时间（含时区）\n此前尝试过的操作\n最短复现步骤\n预期行为\n实际行为\n是否可重复\n附件（日志、截图或录像）\n")
        files={name:binary,guide.name:page,"先读我.txt":opening.encode("utf-8-sig"),"反馈模板.txt":feedback.encode("utf-8-sig")}
        files["SHA256SUMS.txt"]=(f"{spec['digest']}  {name}\n"+f"{sha(page)}  {guide.name}\n").encode("ascii")
        archive=out/spec["kit"]
        with zipfile.ZipFile(archive,"x",zipfile.ZIP_DEFLATED,compresslevel=3) as z:
            for filename,data in files.items():
                z.writestr(filename,data)
        with zipfile.ZipFile(archive) as z:
            assert z.testzip() is None and set(z.namelist())==set(files)
            for filename,data in files.items():
                assert sha(z.read(filename))==sha(data)
        print(archive.name,archive.stat().st_size,sha(archive.read_bytes()))

if __name__=="__main__":
    if len(sys.argv)!=6: raise SystemExit('usage: package_i6_testers.py INSTALLERS GUIDE OUT VERIFIED_IOS_SHA256 VERIFIED_IOS_SIZE')
    pack(*(Path(arg) for arg in sys.argv[1:4]))
