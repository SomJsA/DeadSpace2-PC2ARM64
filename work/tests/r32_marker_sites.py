"""Read-only feature audit of the local Marker source snapshots against R32.
No PC execution, configuration parsing, Android access or patching. Outputs are metadata only.
"""
from pathlib import Path
import hashlib, re, json, csv, struct, bisect
from collections import defaultdict, Counter
import capstone, zipfile

ROOT=Path(__file__).resolve().parents[2]
PC=Path(r'E:\DS2-Severed-Patch\maintenance')
PRE=PC/'upstream-node-review-20261102/Wemino_MarkerPatch'
SRC=PRE/'source/src'
V=PC/'marker331-20261126'
GEN=ROOT/'generated/deadspace2'
OUT=ROOT/'evidence/r32-marker'
OUT.mkdir(exist_ok=True,parents=True)

def read(p):return p.read_text(encoding='utf-8-sig',errors='replace')
def obj(p):return json.loads(read(p))
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,rows):
    with (OUT/p).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
def update(source,delta):
    """Use only diff hunks whose old and surrounding lines match the snapshot."""
    old=source.splitlines()
    result=[]
    i=0
    for line in delta.splitlines():
        if line.startswith('@@ '):
            m=re.match(r'@@ -(\d+),\d+ \+(\d+),\d+ @@',line)
            assert m and i<=int(m[1])-1
            result.extend(old[i:int(m[1])-1])
            i=int(m[1])-1
            assert len(result)==int(m[2])-1
            continue
        if line.startswith('+'):result.append(line[1:]);continue
        assert line[0] in ' -' and line[1:].strip()==old[i].strip(),(i,line[:30])
        if line.startswith(' '):result.append(old[i])
        i+=1
    return result+old[i:]

def tables():
    meta=obj(GEN/'report.json')
    binary=ROOT/'generated/input/deadspace2.exe'
    pe=binary.read_bytes()
    h=hashlib.sha256(pe).hexdigest()
    assert h==meta['image_sha256']==meta['original_sha256']==digest(ROOT/'inputs/game/deadspace2.exe')
    off=struct.unpack_from('<I',pe,60)[0]
    assert pe[off:off+4]==b'PE\0\0'
    start=off+24+struct.unpack_from('<H',pe,off+20)[0]
    image=struct.unpack_from('<I',pe,off+24+28)[0]
    sections=[]
    for i in range(struct.unpack_from('<H',pe,off+6)[0]):
        sec=start+i*40
        ln,rva,raw,pos=struct.unpack_from('<IIII',pe,sec+8)
        flags=struct.unpack_from('<I',pe,sec+36)[0]
        sections.append((image+rva,image+rva+max(ln,raw),pos,bool(flags&0x20000000)))
    def section(addr):return next((s for s in sections if s[0]<=addr<s[1]),None)
    versions=re.findall(r'IsBuildDate\(base, (0x\w+), "([^"]+)"\)',read(SRC/'Initialization/Initialization.cpp'))
    matches=[]
    for va,s in versions:
        addr=int(va,16);lo,hi,pos,_=section(addr)
        if pe[pos+addr-lo:pos+addr-lo+len(s)+1]==s.encode()+b'\0':matches.append(s)
    assert matches==['Feb 24 2011']
    patch=next(p['patch'] for p in obj(V/'additional-patches.json') if p['filename']=='src/Addresses.hpp')
    lines=update(read(SRC/'Addresses.hpp'),patch)
    assert any('GameBuild::V1_0) ? 0 : 1' in x for x in lines)
    targets={};header=''
    for line in lines:
        if line.strip().startswith('//'):header=line.strip()[2:].strip()
        m=re.search(r'/\*\s*(\w+)\s*\*/\s*\{\s*(0x[\dA-Fa-f]+|0)\s*,\s*(0x[\da-fA-F]+|0)\s*\}',line)
        if m:
            assert m[1] not in targets
            targets[m[1]]=(header,int(m[3],16))
    assert len(targets)==261 and targets['ControllerManager_UpdateOneController'][1]==0x77e1e0
    exe={addr for group,addr in targets.values() if section(addr) and section(addr)[3]}
    wanted={f'{x:08X}'.encode() for x in exe}
    vicinity={f'{x-i:08X}'.encode() for x in exe for i in range(1,15)}
    near=defaultdict(set)
    symbols=defaultdict(set)
    owners=defaultdict(set)
    declarations=re.compile(rb'(?m)^void sub_([0-9a-fA-F]{8})\(void\)\s*\{')
    marks=re.compile(rb'(?:/\* 0x|L_)([0-9a-fA-F]{8}):')
    traps={int(t,16)for t in meta['functions_containing_traps']}
    function_count=0
    for filename in meta['sources']:
        buf=(GEN/filename).read_bytes()
        funcs=[(m.start(),m[1].upper()) for m in declarations.finditer(buf)]
        begin=[t[0]for t in funcs]
        function_count+=len(funcs)
        marksfound=[]
        for pos,fn in funcs:
            if fn in wanted:marksfound.append((pos,fn))
        for m in marks.finditer(buf):
            if m[1] in wanted or m[1] in vicinity:marksfound.append((m.start(),m[1]))
        for pos,key in marksfound:
            k=bisect.bisect_right(begin,pos)-1
            if k<0:continue
            va=int(key,16);fn=int(funcs[k][1],16)
            row=filename+':'+str(1+buf.count(b'\n',0,funcs[k][0]))+' sub_'+funcs[k][1].decode()
            near[va].add((row,fn))
            if va not in exe:continue
            owners[va].add((row,fn))
            if fn==va:symbols[va].add(row)
    md=capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
    md.detail=True
    operand={}
    for addr in exe:
        if owners[addr]:continue
        for back in range(1,15):
            prev=addr-back
            if not near.get(prev):continue
            lo,_,p,_=section(prev)
            pos=p+prev-lo
            ins=next(md.disasm(pe[pos:pos+15],prev,count=1),None)
            if not ins or ins.size<=back:continue
            if ((ins.imm_offset and ins.imm_offset<=back<ins.imm_offset+ins.imm_size)
                or (ins.disp_offset and ins.disp_offset<=back<ins.disp_offset+ins.disp_size)):
                operand[addr]=prev
                owners[addr].update(near[prev])
                break
    apk=ROOT/'deliverables/DS2Game-arm64-0.2.12-internal.apk'
    assert digest(apk)=='0edcf44743dbf7b78e8c51539d9cd483748aaaf5b6ad1f5710a784043f9e3e28'
    static=(ROOT/'generated/input/ds2-globals.bin').read_bytes()
    with zipfile.ZipFile(apk) as z:
        assert static in z.read('lib/arm64-v8a/libds2.so')
    magic,base,sz,entry,parts=struct.unpack_from('<8sIIII',static)
    assert magic==b'DS2AOT02' and base==image and parts==935
    off=52+struct.unpack_from('<I',static,48)[0]*20
    spans=[]
    for i in range(parts):
        rva,n=struct.unpack_from('<II',static,off)
        spans.append((base+rva,base+rva+n))
        off+=8+n
    assert off==len(static)
    # Compare only slot metadata in the initialized guest state. Never emit shader words.
    from bisect import bisect_right
    memory=bytearray(sz)
    cursor=52+struct.unpack_from('<I',static,48)[0]*20
    for a,b in spans:
        cursor+=8
        memory[a-base:b-base]=static[cursor:cursor+b-a]
        cursor+=b-a
    def raw_dword(addr):
        lo,_,pos,_=section(addr)
        bb=addr-lo+pos
        n=next(i for i,x in enumerate(sections)if x[0]==lo)
        raw_size=struct.unpack_from('<I',pe,start+n*40+16)[0]
        return int.from_bytes(pe[bb:min(bb+4,pos+raw_size)],'little') if bb<pos+raw_size else 0
    fixes=read(SRC/'Features/Fixes/FixVertexNormals.cpp')
    names={'GlassReflectionVS':'玻璃反射','FlashlightOverlayVS':'照明叠加','MeshParticleVS':'网格粒子','ScreenMeshVS':'屏幕网格','MotionBlurVelocityVS':'运动模糊速度'}
    calls=re.findall(r'ReplaceVertexShader\((?:addr_ShaderTable \+ (0x[\dA-Fa-f]+)|GetAddress\(Addr::(\w+)\)), g_(\w+)\);',fixes)
    assert len(calls)==5
    trials=ROOT/'evidence/r32-saves'
    logs={x['case']:read(trials/'runs'/x['case']/'ds2.log') for x in obj(trials/'cases.json')}
    shaders=[]
    for displacement,sym,name in calls:
        p=targets[sym or 'ShaderTable'][1]+int(displacement or '0',16)
        slots=struct.unpack_from('<4I',memory,p-base)
        pointer=slots[0]
        header=struct.unpack_from('<I',memory,pointer-base)[0] if base<=pointer<base+sz-3 else None
        same=len(set(slots))==1 and header==0xFFFE0300
        seen=[k for k,t in logs.items() if ('vertex shader %08X:'%pointer) in t]
        shaders.append(dict(effect=names[name],name=name,identical_variants=len(set(slots))==1,sm3=header==0xFFFE0300,
            guard=bool(same),log_mentions=len(seen),cases=' '.join(seen)))
    dump('shader-check.csv',shaders)
    rows=[]
    for name,(group,addr) in targets.items():
        loc=section(addr)
        if not addr:kind='该版本无条目'
        elif not loc:kind='映像外'
        elif not loc[3]:
            if any(a<=addr<b for a,b in spans):kind='静态数据'
            elif raw_dword(addr)==0:kind='初值为零'
            else:kind='需检查数据'
        elif addr in operand:kind='指令参数'
        elif symbols[addr]:kind='函数入口'
        elif owners[addr]:kind='函数内部'
        else:kind='需另查'
        links=sorted(owners[addr])
        flagged=any(x[1] in traps for x in links)
        rows.append(dict(group=group,name=name,kind=kind,owners=len(links),
                         trap_flag=int(flagged),location=' | '.join(x[0] for x in links)))
    dump('aot-sites.csv',rows)
    return dict(build=matches[0],hash=h,functions=meta['functions'],declarations=function_count,
                files=len(meta['sources']),features=len(rows),kinds=dict(Counter(x['kind'] for x in rows)),
                overlaps=sum(x['owners']>1 for x in rows),flags=sum(x['trap_flag'] for x in rows),
                snapshot=obj(PRE/'source-verified.json')['source_commit'],
                header_sha256=digest(SRC/'Addresses.hpp'),delta_sha256=digest(V/'additional-patches.json'))

def logs():
    root=ROOT/'evidence/r32-saves'
    rows=[]
    for x in obj(root/'cases.json'):
        base=root/'runs'/x['case']
        engine=read(base/'ds2.log')
        device=read(base/'logcat.txt')
        def first(p,t=engine):
            m=re.search(p,t)
            return m[1] if m else ''
        samples=[float(s) for s in re.findall(r'\[gl\] frame \d+: ([\d.]+) fps',engine)]
        rows.append(dict(case=x['case'],chapter=x['chapter'],campaign=x['kind'],
            surface=first(r'nativeStart data=.*renderer=gles (\d+x\d+)',device),
            initial_backbuffer=first(r'CreateDevice.*backbuffer=(\d+x\d+)'),
            renderer=first(r'\[gl\] Qualcomm / ([^/]+) /'),
            limiter=first(r'frame limit ([0-9.]+), EGL swap interval'),
            samples=len(samples),peak_window_fps=max(samples),
            wildcard=int('ds_slot_*.deadspace2saved)' in engine),
            connects=engine.count('[network] connect '),
            registered=int('Severed episode registered, total=2' in engine)))
    dump('log-samples.csv',rows)
    return dict(runs=len(rows),samples=sum(r['samples'] for r in rows),
        max_fps=max(r['peak_window_fps'] for r in rows),
        chapters=sorted({r['chapter'] for r in rows if r['campaign']=='main' and r['chapter']}),
        wildcard=sum(r['wildcard']for r in rows),connects=sum(r['connects']>0 for r in rows),
        registered=sum(r['registered']for r in rows),
        display={k:dict(Counter(r[k] for r in rows)) for k in ('surface','initial_backbuffer','limiter','renderer')})

if __name__=='__main__':
    result=dict(aot=tables(),logs=logs())
    (OUT/'summary.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    print(json.dumps(result,ensure_ascii=False))
