"""Read-only integration audit for the shipped PC revision and Android host.
Builds no guest program. Does not attach to a device."""
from pathlib import Path
import json,math,struct,re,hashlib,sys,zipfile
import pefile
from settings import ROOT,HERE,BUILD,EV
def text(f):return f.read_text('utf8')
def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def snapshot(trial,native):
    meta=json.loads(text(BUILD/trial/'package.json'))
    apk=BUILD/trial/meta['apk']
    assert digest(apk)==meta['sha256']
    n=BUILD/native/'native'
    j=BUILD/trial/'src'
    for src in [*HERE.glob('Som*.java'),HERE/'LauncherSettings.java']:
        assert digest(j/src.name)==digest(src),src.name
    assert digest(n/'som.inc')==digest(HERE/'som.inc')
    with zipfile.ZipFile(apk) as z:
        assert z.testzip() is None
        settings=json.loads(z.read('assets/ds2-settings.json'))
        assert z.read('lib/arm64-v8a/libds2.so')==(n/'libds2.so').read_bytes()
    g=ROOT/'generated/deadspace2'
    def unit(num):return text(g/f'functions_{num:04d}.c')
    pc=pefile.PE(str(ROOT/'inputs/game/deadspace2.exe'),fast_load=True)
    def code(addr,size):return pc.get_data(addr-pc.OPTIONAL_HEADER.ImageBase,size)
    get=code(0x86a170,24)
    assert get==bytes.fromhex('8b91f803000033c085d2740b83c2f074068b81f4030000c3'),get.hex()
    u=unit(360)
    assert '0x0086A170: mov edx, dword ptr [ecx + 0x3f8]' in u and '0x0086A181: mov eax, dword ptr [ecx + 0x3f4]' in u
    calls=[0xe9f4a3,0xe9f623,0xea0f68,0xea1939,0xea1977,0xea1983,0xea1d58]
    for va in calls:
        b=code(va,5)
        assert b[0]==0xe8 and va+5+int.from_bytes(b[1:],'little',signed=True)==0x86a170
    # Inline implementations of the same weak-reference checks.
    inlined=[(361,0x870c50,0x870c5f),(363,0x875201,0x875212),(366,0x884acc,0x884add),(372,0x8aa73b,0x8aa74e)]
    for num,r,i in inlined:
        t=unit(num)
        for addr,offset in [(r,'3f8'),(i,'3f4')]:
            assert re.search(f'0x{addr:08X}: mov .*0x{offset}',t)
    m=unit(478)
    for va in (0xea1939,0xea1977,0xea1983):
        assert f'0x{va:08X}: call 0x86a170' in m
    assert code(0xea1947,4)==bytes.fromhex('7eef5ddc') and code(0xea19a6,4)==bytes.fromhex('7eef5ddc')
    # Cross-check every scaler branch in the exact sources sent to clang.
    factor=struct.unpack('<f',code(0x1b32158,4))[0]
    cap=struct.unpack('<f',code(0x1aa5ed0,4))[0]
    assert abs(720*factor-1)<1e-6 and cap==1.0
    menus={}
    for num,ids in ((363,[0x875370,0x875390,0x8756a0,0x8756c0,0x8753c0,0x875400,0x875440,0x875480]),
                    (484,[0xeb3c40,0xeb3c80]),(488,[0xec4fa0,0xec4fd0])):
        source=text(n/f'functions_{num:04d}.c')
        for addr in ids:
            section=source.split(f'void sub_{addr:08X}(void) {{',1)[1].split('\nvoid sub_',1)[0]
            page=8 if num!=363 else (4 if addr not in (0x8753c0,0x875400,0x875440,0x875480) else 11)
            group=6 if page==8 else 5
            start=section.split(f'L_{addr:08X}:\n',1)[1].splitlines()[0]
            assert f'if(som_direction(ecx,{group},{page}))' in start
            if page==8:
                assert 'goto L_00EB3AC0;' in start and 'L_00EB3AC0:' in section
            else:assert 'esp += 4; { RECOMP_REGS_OUT(); return; }' in start
            assert f'RECOMP_CALL(sub_{addr:08X});' in unit(494 if page==8 else 372)
            menus[hex(addr)]=page
    assert len(menus)==12
    for pa,pb,nbytes in ((0x875370,0x8756a0,24),(0x875390,0x8756c0,36)):
        assert code(pa,nbytes)==code(pb,nbytes)
        assert f'RECOMP_CALL(sub_{pb:08X});' in unit(373)
    assert 'som_commit_focus(' not in text(n/'som.inc').split('void som_tick(',1)[1]
    print('PASS',len(menus),'native menu actions, no focus changes in idle update')
    sites=[(432,0xb90138,1),(432,0xb9016a,1),(442,0xbb8801,2),(442,0xbb8830,2)]
    for idx,(num,va,reg) in enumerate(sites):
        t=text(n/f'functions_{num:04d}.c')
        assert f'if (!som_font_enabled()) _xmm[0] = _xmm[{reg}]; /* 0x{va:08X}' in t
        assert f'L_{va+3:08X}:\n    _xmm[0].f32[0] = som_font_apply(_xmm[0].f32[0], {idx});' in t
    scale=next(v for v in settings['items'] if v['id']=='fontScale')
    assert scale['default']==100 and scale['marker'] and not scale['quick']
    samples={}
    for height in [540,720,900,1080,1350,1620,2160]:
        s=height*factor
        samples[height]={k:round(min(cap,s) if not k else s*k/100,4) for k in scale['values']}
    assert samples[1080][0]==1 and samples[1080][125]==1.875 and samples[2160][100]==3
    print('PASS getter +',len(calls),'direct callers,',len(inlined),'inline reads, tube interface, 4 font sites and',len(samples)*len(scale['values']),'scale cases')
    return dict(trial=trial,apk_sha256=meta['sha256'],signer=meta['signer'],native=native,source_sha256=digest(HERE/'som.inc'),
        menu_transition_page=menus,nearby_getter='0x0086A170',calls=[hex(x)for x in calls],inline_pairs=[[hex(x),hex(y)]for _,x,y in inlined],
        tube_lookup='0x00EA1970',tube_check='0x00EA1920',font_sites=[hex(v)for _,v,_ in sites],
        font_expected_relative_to_720p=samples,font_labels=scale['labels'])
if __name__=='__main__':
    info=snapshot(sys.argv[1],sys.argv[2])
    if '--write' in sys.argv:(EV/'integration.json').write_text(json.dumps(info,ensure_ascii=False,indent=2)+'\n','utf8')
