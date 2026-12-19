"""Stage the iOS touch state bridge against the same PC revision as Android R57."""
from pathlib import Path
import hashlib
import json
import sys
import tarfile

ROOT=Path("F:/DS2-Android-DSH")
DEFAULT_AOT=ROOT/"work/build/ios-r1/aot-src"
DEFAULT_SNAPSHOT=ROOT/"work/build/dev-047/t6/native/som.inc"
SNAPSHOT_SHA="c503b232a1848a6b23135b17949988ccd089eef570b4f724729a02fd467e2495"
HANDLERS={
    363:((0x875370,4),(0x875390,4),(0x8756a0,4),(0x8756c0,4),
         (0x8753c0,11),(0x875400,11),(0x875440,11),(0x875480,11)),
    484:((0xeb3c40,8),(0xeb3c80,8)),
    488:((0xec4fa0,8),(0xec4fd0,8)),
}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def once(text,old,new):
    if text.count(old)!=1:
        raise ValueError(f"Unexpected guest code at {old!r}")
    return text.replace(old,new)

def prepare(aot, snapshot, out):
    raw=snapshot.read_bytes()
    if sha(raw)!=SNAPSHOT_SHA:
        raise ValueError("The verified Android snapshot source changed")
    # Leave subtitle patches in the existing iOS profile. This bridge only
    # transports touch-related state and queues focus changes.
    snap=raw.decode("utf-8").split("/* Called at the same four scalar sites",1)[0]
    snap=once(snap,"    if(!a)return;","    if(!som_range(a,0x54))return;")
    snap=once(snap,"p<0x10000","!som_range(p,0x1754)")
    files={"ios/host/ds2_touch_snapshot.c":("#include \"host.h\"\n"+snap).encode()}
    original={}
    for part,handlers in HANDLERS.items():
        name=f"generated/deadspace2/functions_{part:04d}.c"
        old=(aot/name).read_bytes()
        original[name]=sha(old)
        text=old.decode().replace("\r\n","\n")
        for pc,page in handlers:
            start=text.index(f"void sub_{pc:08X}(void) {{")
            end=text.find("\nvoid sub_",start+5)
            if end<0:
                end=len(text)
            method=text[start:end]
            anchor=f"L_{pc:08X}:\n"
            if page==8:
                assert method.count("L_00EB3AC0:")==1
                tail="goto L_00EB3AC0;"
            else:
                assert "RECOMP_REGS_OUT(); return;" in method
                tail="esp += 4; { RECOMP_REGS_OUT(); return; }"
            hook=f"    {{ extern int som_direction(unsigned,unsigned,unsigned); if(som_direction(ecx,{6 if page==8 else 5},{page})){{ {tail} }} }}\n"
            text=text[:start]+once(method,anchor,anchor+hook)+text[end:]
        files[name]=text.encode()
    name="generated/deadspace2/functions_0626.c"
    old=(aot/name).read_bytes()
    original[name]=sha(old)
    label="L_013E2CF0:\n"
    files[name]=once(old.decode().replace("\r\n","\n"),label,label+"    { extern void som_tick(unsigned,unsigned); som_tick(ecx,0x013E2CF0); }\n").encode()
    out.mkdir(parents=True)
    for name,data in files.items():
        path=out/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(data)
    manifest=dict(verify_before=original,verify_after={name:sha(data) for name,data in files.items()})
    (out/"touch-bridge.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    print(json.dumps({"snapshot":SNAPSHOT_SHA,"aot_units":list(original),"files":len(files)}))

if __name__=="__main__":
    prepare(DEFAULT_AOT, DEFAULT_SNAPSHOT, Path(sys.argv[1]))
