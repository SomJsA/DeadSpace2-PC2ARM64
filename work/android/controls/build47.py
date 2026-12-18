"""Build the context-sensitive controls from the signed dev-046 payload and verified host cache."""
from pathlib import Path
import sys,json,zipfile,shutil,re
from build46 import R,P,v,read,emit,PRESETS,source
sys.path.insert(0,str(R/'work/r43'))
from audio_fix import link,sign
BASE=R/'work/build/dev-046/c2'
OUT=R/'work/build/dev-047'
VERSION='0.2.26-internal'
CODE=28
PIN='85398b7c1c01108cbf1c6aa00ac993b89011352b5722d627d436a37bb129e975'
N=R/'work/build/r41/n6/native'
SOUND=R/'work/build/r43/sound1/native'
def native(out,original,probe=False):
    d=out/'native'
    d.mkdir()
    lib=d/'libds2.so'
    rsp=SOUND/'link.rsp'
    source_code=read(N/'files.c')
    template=read(R/'work/r41/som.inc')
    assert template==read(N/'som.inc')
    assert len(read(rsp).splitlines())==867
    link(rsp,lib)
    assert v.sha(lib)==original, 'baseline object cache drift'
    v.OUT=d
    # Keep the 220-word interface intact. 22 and 23 were reserved. No addresses cross the UI boundary.
    snapshot=v.change(template,'    if(r[4]==1){r[30]', '    if(r[4]==1){r[22]=obs.lastState[4];r[30]')
    snapshot=v.change(snapshot,'    static __thread unsigned prior[9];',read(P/'panel_snapshot.inc')+'\n    static __thread unsigned prior[9];')
    snapshot=v.change(snapshot,'    v[3]=at;v[4]=n;', '    v[3]=at;v[4]=n;\n'+read(P/'bench_snapshot.inc'))
    if probe:
        snapshot=v.change(snapshot,'    if(m==4){','    if(m==4){\n'+read(P/'panel_probe.inc'))
    emit(d/'som.inc',snapshot)
    for name in ('r34_profile.inc','r34_schema.h','ds2_smart_display.h','scale.inc'):
        shutil.copyfile(N/name,d/name)
    _,obj=v.compile_obj((v.H/'files.c',source_code))
    emit(d/'link.rsp',v.change(read(rsp),(N/'files.o').as_posix(),obj.as_posix()))
    link(d/'link.rsp',lib)
    assert (b'[probe47]' in lib.read_bytes())==probe
    emit(d/'proof.json',json.dumps(dict(reused=866,original=original,modified=v.sha(lib),snapshot=v.sha(d/'som.inc'),probe=probe),indent=2))
    return lib
def build(label):
    assert re.fullmatch('[a-z0-9]+',label)
    probe=label in ('p1','p2','p3')
    out=OUT/label
    parent=json.loads(read(BASE/'package.json'))
    old=R/'deliverables'/parent['apk']
    assert v.sha(old)==PIN==parent['sha256'] and v.verify(old)==parent['signer']
    out.mkdir(parents=True,exist_ok=False)
    lib=native(out,parent['entries'][v.SO],probe)
    src=out/'src'
    if probe:
        shutil.copytree(BASE/'src',src)
    else:
        source(src)
        shutil.copyfile(P/'SomPanel.java',src/'SomPanel.java')
        grid=src/'SomGrid.java'
        emit(grid,v.change(read(grid),'    void stop(){','    boolean moving(){return target!=0;}\n    void stop(){'))
        emit(src/'MainActivity.java',v.change(read(src/'MainActivity.java'),'Android   ·   0.2.24','Android   ·   '+VERSION.split('-')[0]))
    jar=v.SDK/'platforms/android-35/android.jar'
    java=Path(v.ENV['JAVA_HOME'])/'bin'
    classes=out/'classes';dex=out/'dex'
    classes.mkdir();dex.mkdir()
    v.run(java/'javac.exe','-encoding','UTF-8','--release','8','-Xlint:-options','-classpath',jar,'-d',classes,*sorted(src.glob('*.java')))
    v.run(v.BT/'d8.bat','--release','--min-api','29','--lib',jar,'--output',dex,*sorted(classes.rglob('*.class')))
    raw=out/'raw.apk'
    manifest=out/'AndroidManifest.xml'
    shutil.copyfile(BASE/manifest.name,manifest)
    version,code=(parent['version'],parent['code']) if probe else (VERSION,CODE)
    v.run(v.BT/'aapt2.exe','link','-o',raw,'-I',jar,'--manifest',manifest,'--min-sdk-version','29','--target-sdk-version','35','--version-code',code,'--version-name',version)
    with zipfile.ZipFile(raw,'a',compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z,zipfile.ZipFile(old) as before:
        for k in before.namelist():
            if k==v.SO:z.write(lib,k)
            elif k.startswith('assets/controls/') and not probe:z.write(P/Path(k).name,k)
            elif k.startswith(('assets/','lib/')):z.writestr(k,before.read(k))
        z.write(dex/'classes.dex','classes.dex')
    meta=sign(out,raw,version,code)
    diff={k for k,h in meta['entries'].items() if parent['entries'].get(k)!=h}
    assert parent['signer']==meta['signer'] and set(meta['entries'])==set(parent['entries'])
    assert v.SO in diff and diff<={v.SO,'AndroidManifest.xml','classes.dex',*('assets/controls/'+k+'.json' for k in PRESETS)}
    if not probe: assert 'classes.dex' in diff
    badges=v.run(v.BT/'aapt2.exe','dump','badging',out/meta['apk'])
    assert re.findall(r"^uses-permission: name='([^']+)'",badges,re.M)==['android.permission.INTERNET']
    print("PASS",sorted(diff))
if __name__=='__main__':build(sys.argv[1])
