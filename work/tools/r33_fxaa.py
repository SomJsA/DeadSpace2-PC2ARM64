"""Android-only native display with the in-game EdgeAA toggle driving local Marker FXAA.
Uses the locally supplied shader for internal testing. No registry, ini or benchmark switches.
Read the game option at the pass and material checks without changing the shared postprocessing mask.
"""
import re,struct
from pathlib import Path
import ds2_variant as v
R,H,G=v.R,v.H,v.G
def shader():
    p=Path('E:/DS2-Severed-Patch/REPO/MarkerPatch/src/Shaders/FXAAPS.hpp')
    fx=bytes(int(h,16) for h in re.findall(r'0x([a-fA-F0-9]{2})',p.read_text()))
    assert len(fx)==3472 and v.sha(fx)=='ef8cdff1377be68b290e047a12256e8c3efa465806097f9ab58f9873183a1101'
    # Pin the exact Android input image as well as the replacement.
    glob=(R/'generated/input/ds2-globals.bin').read_bytes()
    _,base,sz,_,parts=struct.unpack_from('<8sIIII',glob)
    cur=52+struct.unpack_from('<I',glob,48)[0]*20
    mem=bytearray(sz)
    for i in range(parts):
        off,n=struct.unpack_from('<II',glob,cur)
        mem[off:off+n]=glob[cur+8:cur+8+n]
        cur+=n+8
    stock=bytes(mem[0x1eb6070-base:0x1eb6070-base+1516])
    assert v.sha(stock)=='59dcea642fc98566691b472ee8173d402e22c21f2fcc0903f70cbd553750489b'
    assert struct.unpack_from('<4I',mem,0x1ebb850-base)==(0x1eb6070,)*4
    idx=struct.unpack_from('<I',mem,0x1c31628-base)[0]-base
    assert mem[idx:idx+7]==b'EdgeAA\0'
    def fnv(buf):
        h=2166136261
        for val in buf:h=(h^val)*16777619 & 0xffffffff
        return f'0x{h:08x}u'
    assert fnv(stock)=='0x94101a28u'
    return fx,fnv(fx)

def apply(files,extras,draw_state=False):
    fx,tag=shader()
    f=H/'files.c'
    a='    add_mount(PORT_GAME_ROOT, "%s", game);'
    files[f]=v.change(f.read_text(),a,'''    /* The Windows installer normally prepares this settings directory. */
    char cfgdir[1024];
    int cfglen=snprintf(cfgdir,sizeof cfgdir,"%s/AppData/Local/EA Games/Dead Space 2",data);
    if(cfglen>0 && cfglen<(int)sizeof cfgdir) mkdirs(cfgdir);
'''+a)
    f=G/'functions_0267.c'
    old=f.read_text()
    a='#include "functions.h"'
    t=v.change(old,a,a+'\nextern unsigned ds2_edge_mask(unsigned option,unsigned original);')
    i=t.index('L_006E760A:\n')
    j=t.index('L_006E7616:\n',i)
    assert '0x006E760A: test dword ptr [0x20349c0], 0x400000' in t[i:j]
    files[f]=t[:i]+v.change(t[i:j], '_flag_a = (uint32_t)(MEM32(0x20349C0));',
        '_flag_a = ds2_edge_mask(MEM8(0x1C31677),MEM32(0x20349C0));')+t[j:]
    if draw_state:
        # The pass checks this bit first and sends a separate copy of the bit as
        # a material parameter at 0x006E73EB. Keep both views of EdgeAA aligned.
        # A third test chooses whether the pass is needed before submission.
        for reg,addr in [('edx','006E73EB'),('eax','006E75BF')]:
            a=f'{reg} = MEM32(0x20349C0); /* 0x{addr}:'
            files[f]=v.change(files[f],a,a.replace('MEM32(0x20349C0)','ds2_edge_mask(MEM8(0x1C31677),MEM32(0x20349C0))'))
    f=H/'d3d9_shader.c'
    a='d3d_shader *d3d_shader_create(d3d_device *dev, int pixel, gva_t bytecode)'
    t=v.change(f.read_text(),a,'#include "ds2_fxaa.inc"\n'+a)
    extras['ds2_fxaa.inc']=('// MarkerPatch src/Shaders/FXAAPS.hpp. Local verified input, unchanged.\nstatic const unsigned char ds2_fxaa[] = {' + ','.join(map(str,fx))+'};\n').encode()
    t=v.change(t,'    s->size = size;', '''    const uint8_t *code_bytes = GPTR(bytecode);
    if(pixel && bytecode==0x01eb6070u && size==1516){
        uint32_t tag=2166136261u;
        for (uint32_t k=0;k<size;k++) tag=(tag^code_bytes[k])*16777619u;
        if(tag==0x94101a28u){
            code_bytes=ds2_fxaa;
            size=sizeof ds2_fxaa;
            void_log("[aa] shader=Marker-FXAA bytes=%u",size);
        }
    }
    s->size = size;''')
    files[f]=v.change(t,'memcpy(s->bytecode, GPTR(bytecode), size);','memcpy(s->bytecode, code_bytes, size);')
    f=H/'d3d9_gl.c'
    a='static int gl_draw(d3d_device *d,'
    t=v.change(files[f],a,'''static unsigned ds2_fxaa_draws;
unsigned ds2_edge_mask(unsigned option,unsigned original) {
    static int last=-1;
    if(last!=(int)option){
        void_log("[aa] option=%u original-bit=%u",option,!!(original&0x400000u));
        last=(int)option;
    }
    if(option>1u) return original;
    return (original&~0x400000u) | (option<<22);
}
'''+a)
    a='    /* GL errors stay set until read: present checks once per frame, a traced'
    t=v.change(t,a,f'''    if(ps && ps->size=={len(fx)} && shader_tag(ps)=={tag}) ++ds2_fxaa_draws;
'''+a)
    a='        if (fps_start.tv_sec && frames) void_thunk_stats(frames);'
    files[f]=v.change(t,a,'''        if (fps_start.tv_sec && frames)
            void_log("[aa] frame=%u frames=%u fxaa=%u",dev->frame,frames,ds2_fxaa_draws);
        ds2_fxaa_draws=0;
'''+a)
