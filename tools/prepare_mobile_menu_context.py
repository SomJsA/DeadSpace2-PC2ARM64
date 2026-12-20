"""Stage the shared gameplay/menu policy without replacing either device build."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "work/build"
ANDROID = BUILD / "d84"
IOS = BUILD / "ios-touch"
HOST = ROOT / "work/host/ds2_menu_context.c"
AOT = "generated/deadspace2/functions_0299.c"
PIN = "a86a5f798d665f21f78ff4b49b288eab74e963eeb0aaea1b1a0799a91fec087a"
SONAME = "lib/arm64-v8a/libds2.so"


def replace(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"Expected one source anchor for {old!r}")
    return source.replace(old, new)


def edit(source, changes):
    for old, new in changes:
        source = replace(source, old, new)
    return source


def sha(data):
    return hashlib.sha256(data).hexdigest()


def lift(source):
    anchor = "L_007701D5:\n"
    return replace(source, anchor, anchor+"    { extern void ds2_game_menu_tick(void); ds2_game_menu_tick(); }\n")


def java(source):
    return edit(source, (
        ("ROUTE_TAIL_MS=4000, MENU_SETTLE_MS=1200;", "ROUTE_TAIL_MS=4000;\n    private static final int SHOW_MENU=1;"),
        ("    private long menuPendingSince=-1,pauseRequestedUntil;", "    private int touchContext;"),
        ("boolean drag,armed,held,expanded;", "boolean drag,armed,held,expanded,noSnapshot;"),
        ("running=false;keepingGameplay=false;menuPendingSince=-1;pauseRequestedUntil=0;", "running=false;keepingGameplay=false;"),
        ('''        boolean actor=s[0]!=0&&(s[1]&0x40000000)==0;
        // A missing or restricted player sample is common between scripted states.
        // Keep continuous controls through the gap. Pause and facility pages have their own paths.
        if(actor||!active||screen!=0)menuPendingSince=-1;
        else if(menuPendingSince<0)menuPendingSince=t;
        keepingGameplay=menuPendingSince>=0&&t-menuPendingSince<MENU_SETTLE_MS&&t>=pauseRequestedUntil;
        boolean on=actor||keepingGameplay;
        int pane=actor?(s[4]!=0?s[4]:(s[1]&0x200000)!=0?1:0):0;''',
         '''        boolean actor=s[0]!=0&&(s[1]&0x40000000)==0;
        int livePane=actor?(s[4]!=0?s[4]:(s[1]&0x200000)!=0?1:0):-1;
        touchContext=game.nativeMenuLayout(livePane,touchContext);
        boolean on=(touchContext&SHOW_MENU)==0;
        keepingGameplay=on&&!actor;
        int pane=!on?0:actor?livePane:screen;'''),
        ('" sample="+s[0]+"/"', '" game="+(touchContext>>>8)+" sample="+s[0]+"/"'),
        ("if(screen!=0)panelChanged(t);", "if(screen!=0&&!keepingGameplay)panelChanged(t);"),
        ("if(screen==3&&panel.busy()", "if(screen==3&&!keepingGameplay&&panel.busy()"),
        ("if(screen>=2&&direct.moving()", "if(screen>=2&&!keepingGameplay&&direct.moving()"),
        ("if(screen>=2&&station.moving()", "if(screen>=2&&!keepingGameplay&&station.moving()"),
        ("if(screen==1&&panel.grid(s)", "if(screen==1&&!keepingGameplay&&panel.grid(s)"),
        ("        if(k==PAUSE)pauseRequestedUntil=now()+MENU_SETTLE_MS;\n", ""),
        ("        if(keepingGameplay)return new Contact(x<q.w/2?WALK:LOOK,x,y);", '''        if(keepingGameplay){
            if(screen!=0)return new Contact(NONE,x,y);
            if(q.touch(RIG,x,y))return new Contact(RIG,x,y);
            if((expanded||q.pauseAlways)&&q.touch(PAUSE,x,y))return new Contact(PAUSE,x,y);
            return new Contact(x<q.w/2?WALK:LOOK,x,y);
        }'''),
        ("        if(keepingGameplay)return;", '''        if(keepingGameplay||f.noSnapshot){
            if(screen==0&&!f.drag&&held<330){
                if(k==PAUSE)openPanel(PAUSE);
                else if(k==RIG){expanded=!expanded;cancelPath();}
            }
            return;
        }'''),
        ("f.expanded=expanded||keepingGameplay;", "f.expanded=expanded||keepingGameplay;f.noSnapshot=keepingGameplay;"),
        ("if(f.kind==RIG&&!f.drag&&!f.held&&t-f.down>=RIG_HOLD_MS)",
         "if(f.kind==RIG&&!f.noSnapshot&&!f.drag&&!f.held&&t-f.down>=RIG_HOLD_MS)"),
    ))


def objc(source):
    return edit(source, (
        ("extern int som_focus", "extern unsigned ds2_touch_context(int,unsigned);\nenum { DS2ShowMenu=1 };\nextern int som_focus"),
        ("CFTimeInterval _lastLook,_castEnds,_meleeUntil,_menuPendingSince,_pauseRequestedUntil;",
         "CFTimeInterval _lastLook,_castEnds,_meleeUntil;\n    unsigned _touchContext;"),
        ("_pane=-1;_menuPendingSince=-1;", "_pane=-1;"),
        ('''    int rawPane=ds2_touch_panel(state);
    int pane=ds2_touch_layout(rawPane,_pane,now,_pauseRequestedUntil,&_menuPendingSince);
    _keepingGameplay=pane==0&&rawPane<0;
    int subpage=pane==1?state[22]:pane>1?state[32]:0;
    int tab=pane>=2?state[33]:0,ticket=pane>=2?state[20]:0;''',
         '''    int rawPane=ds2_touch_panel(state);
    _touchContext=ds2_touch_context(rawPane,_touchContext);
    int pane=(_touchContext&DS2ShowMenu)?-1:rawPane>=0?rawPane:MAX(_pane,0);
    _keepingGameplay=pane>=0&&rawPane<0;
    int subpage=_keepingGameplay?_subpage:pane==1?state[22]:pane>1?state[32]:0;
    int tab=_keepingGameplay?_tab:pane>=2?state[33]:0;
    int ticket=_keepingGameplay?_ticket:pane>=2?state[20]:0;'''),
        ('ios_trace("[touch] pane=%d->%d actor=%d flags=%08x nativePanel=%d slot=%d",\n                  _pane,pane,state[0],',
         'ios_trace("[touch] pane=%d->%d nativeMenu=%u actor=%d flags=%08x nativePanel=%d slot=%d",\n                  _pane,pane,_touchContext>>8,state[0],'),
        ("    memcpy(_state,state,sizeof state);", "    if(!_keepingGameplay)memcpy(_state,state,sizeof state);"),
        ('''    if(_keepingGameplay)return (TouchTarget){.control=p.x<CGRectGetMidX(self.bounds)?TouchMove:TouchLook};
    for(NSUInteger i=0;i<_targetCount;i++)if(_targets[i].control!=TouchNone&&CGRectContainsPoint(_targets[i].hit,p))return _targets[i];''',
         '''    for(NSUInteger i=0;i<_targetCount;i++){
        TouchControl control=_targets[i].control;
        if(control==TouchNone||!CGRectContainsPoint(_targets[i].hit,p))continue;
        if(!_keepingGameplay||(_pane==0&&(control==TouchRig||control==TouchPause||control==TouchPad)))return _targets[i];
    }
    if(_keepingGameplay)return (TouchTarget){.control=_pane!=0?TouchNone:p.x<CGRectGetMidX(self.bounds)?TouchMove:TouchLook};'''),
        ("    if(button==DS2Start)_pauseRequestedUntil=tickTime()+DS2MenuSettleMs/1000.;\n", ""),
        ('''    if(f.motionOnly)return;
    double hold=now-f.pressed;''', '''    double hold=now-f.pressed;
    if(_keepingGameplay||f.motionOnly){
        if(_pane==0&&f.context==0&&!f.moved&&hold<.33&&!(ds2_touch_context(-1,_touchContext)&DS2ShowMenu)){
            if(f.control==TouchPause)[self open:DS2Start];
            else if(f.control==TouchRig)_expanded=!_expanded;
        }
        return;
    }'''),
        ("    int live=ds2_touch_panel(state);\n    if(live!=f.context", "    int live=ds2_touch_panel(state);\n"
         "    if(ds2_touch_context(live,_touchContext)&DS2ShowMenu)live=-1;\n    if(live!=f.context"),
    ))


def write(path, text):
    path.write_text(text, encoding="utf-8", newline="\n")


def android_sources(destination):
    shutil.copytree(BUILD/"d83/t1/src", destination)
    for filename, action in (
        ("SomPad.java", java),
        ("GameActivity.java", lambda s: replace(s, "    native void nativeSom(int[] status);",
                                                 "    native void nativeSom(int[] status);\n    native int nativeMenuLayout(int livePane,int previous);")),
        ("MainActivity.java", lambda s: s.replace("Android   ·   0.2.63", "Android   ·   0.2.64")),
    ):
        path = destination/filename
        write(path, action(path.read_text(encoding="utf-8")))


def build_android():
    sys.path.insert(0, str(ROOT/"work/android/controls"))
    import build77_touch_state as controls
    import build79_clflush as native

    parent = BUILD/"d82/t1"
    staging = ANDROID/"r62-input"
    staging.mkdir(parents=True, exist_ok=True)
    meta = json.loads((parent/"package.json").read_text(encoding="utf-8"))
    assert meta["sha256"] == PIN
    meta["apk"] = "R62/SomJs-DS2-Android-arm64-0.2.62.apk"
    write(staging/"package.json", json.dumps(meta, indent=2)+"\n")
    shutil.copyfile(parent/"AndroidManifest.xml", staging/"AndroidManifest.xml")

    native_dir = ANDROID/"native"
    native_dir.mkdir(exist_ok=True)
    baseline = BUILD/"d79/native/link.rsp"
    old = BUILD/"d79/native/libds2.so"
    assert sha(old.read_bytes()) == meta["entries"][SONAME]
    response = (baseline.read_text(encoding="utf-8")).splitlines()
    flags = json.loads((ROOT/"build/android/libds2.json").read_text(encoding="utf-8"))
    code = ROOT/AOT
    guest = native_dir/code.name
    write(guest, lift(code.read_text(encoding="utf-8")))
    guest_obj = guest.with_suffix(".o")
    host_obj = native_dir/"ds2_menu_context.o"
    clang = native.LLVM/"clang.exe"
    subprocess.run([clang,*flags["generated_cflags"],"-I"+str(code.parent),"-c",guest,"-o",guest_obj],cwd=ROOT,check=True)
    subprocess.run([clang,*flags["cflags"],"-DPORT_ANDROID_APP","-std=gnu11","-Werror","-c",HOST,"-o",host_obj],cwd=ROOT,check=True)
    match = [i for i,line in enumerate(response) if line.endswith('/functions_0299.o"')]
    assert len(match) == 1
    response[match[0]] = f'"{guest_obj.as_posix()}"'
    response.insert(0, f'"{host_obj.as_posix()}"')
    rsp = native_dir/"link.rsp"
    write(rsp, "\n".join(response)+"\n")
    library = native_dir/"libds2.so"
    native.link(rsp,library)
    symbols=subprocess.check_output([native.LLVM/"llvm-nm.exe","-D",library],text=True)
    assert "Java_io_github_ds2port_GameActivity_nativeMenuLayout" in symbols
    assert all(f"[clflush] no-op site={pc}".encode() in library.read_bytes() for pc in ("00853E70","00853E77"))

    controls.run = controls.v.run
    controls.v.run = controls.build_tool
    controls.assemble("t1",staging,ANDROID,PIN,"0.2.64",66,android_sources,False,
                      {SONAME:library},application_id="com.somjs.ds2.android")
    product = ANDROID/"t1/DS2Game-arm64-0.2.64.apk"
    with ZipFile(product) as result, ZipFile(ROOT/"deliverables"/meta["apk"]) as before:
        assert result.testzip() is None and sha(result.read(SONAME)) == sha(library.read_bytes())
        changed={n for n in before.namelist() if not n.startswith("META-INF/") and result.read(n)!=before.read(n)}
        assert changed == {"AndroidManifest.xml","classes.dex",SONAME},changed
    candidate = product.with_name("SomJs-DS2-Android-arm64-0.2.64-MenuTest.apk")
    shutil.copyfile(product,candidate)
    print(candidate,sha(candidate.read_bytes()))


def version(source):
    return source.replace("I16","I17").replace("0.2.37","0.2.38").replace(
        "<key>CFBundleVersion</key>\n\t<string>19</string>",
        "<key>CFBundleVersion</key>\n\t<string>20</string>")


def stage_ios():
    old = IOS/"i16/i16-input-context.zip"
    payload = {}
    manifest = {}

    def add(name, before, after):
        payload[name]=after
        manifest[name]={"before":sha(before) if before is not None else None,"after":sha(after)}

    with ZipFile(old) as package:
        exact = json.loads(package.read("manifest.json"))
        for name, transform in (
            ("ios/DS2CompactPad.m",objc),
            ("ios/DS2TouchPolicy.h",lambda _: (ROOT/"work/ios/controls/compact/DS2TouchPolicy.h").read_text(encoding="utf-8")),
            ("ios/Info.plist",version),
            ("ios/DS2Preferences.m",version),
            ("ios/ios_main.m",version),
            ("ios/build_ipa.py",version),
        ):
            before = package.read(name)
            assert sha(before) == exact[name]["after"]
            add(name,before,transform(before.decode()).encode())
    guest = (BUILD/"ios-r1/aot-src"/AOT).read_bytes()
    assert sha(guest) == "00290aab5713c741b61bbb304d47d70e706eed8d87a39f3fc4d311926ddb604f"
    add(AOT,guest,lift(guest.decode()).encode())
    add("ios/host/ds2_menu_context.c",None,HOST.read_bytes())
    out = IOS/"i17/i17-game-menu-context.zip"
    out.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(out,"w") as package:
        package.writestr(ZipInfo("manifest.json"),json.dumps(manifest,indent=2)+"\n",ZIP_DEFLATED)
        for name,data in payload.items():
            package.writestr(ZipInfo(name),data,ZIP_DEFLATED)
    print(out,sha(out.read_bytes()))


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target",choices=("android","ios"))
    if parser.parse_args().target=="android":
        build_android()
    else:
        stage_ios()
