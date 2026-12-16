"""Compare local vertex shader pairs with the R32 GLES 3 translator, metadata only."""
from pathlib import Path
import re, struct, subprocess, ast, csv
from r32_marker_sites import ROOT, SRC, V, GEN, OUT, read, obj, update, dump
host=ROOT/'ext/android-win32-d3d9-host'
build=ROOT/'work/build/r32-marker-audit'
build.mkdir(exist_ok=True,parents=True)
mojo=host/'reference/mojoshader'
tools=ast.parse(read(host/'tools/test_vkd3d.py'))
args={x.targets[0].id:ast.literal_eval(x.value) for x in tools.body if isinstance(x,ast.Assign) and isinstance(x.targets[0],ast.Name) and x.targets[0].id in ('MOJO','MOJO_FLAGS')}
helper=read(host/'host/d3d9_shader.c')
head=helper[helper.index('static uint8_t *with_synthetic_ctab('):helper.index('d3d_shader *d3d_shader_create(')]
src=r"""
#include <fcntl.h>
#include <io.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "mojoshader.h"
#define FOURCC(a,b,c,d) (0x42415443u)
"""+head+r"""
static const MOJOSHADER_parseData* convert(uint8_t *buf, uint32_t n){
    return MOJOSHADER_parse(MOJOSHADER_PROFILE_GLSLES3,"main",buf,n,NULL,0,NULL,0,NULL,NULL,NULL);
}
int main(void) {
    uint8_t buf[65536]; _setmode(_fileno(stdin),_O_BINARY);
    uint32_t n=(uint32_t)fread(buf,1,sizeof buf,stdin);
    if(n<8 || n>=sizeof buf) return 2;
    const MOJOSHADER_parseData *p=convert(buf,n);
    uint8_t *copy=NULL;
    if(p && p->error_count && (strstr(p->errors[0].error,"without a CTAB") || strstr(p->errors[0].error,"corrupt CTAB"))) {
        uint32_t len=n,cap=0;
        uint8_t *stripped=NULL;
        int corrupt=strstr(p->errors[0].error,"corrupt CTAB")!=NULL;
        if(corrupt) stripped=strip_leading_ctab(buf,n,&len);
        if(!corrupt || stripped) {
            copy=with_synthetic_ctab(stripped?stripped:buf,len,0,&cap);
            MOJOSHADER_freeParseData(p);free(stripped);
            p=convert(copy,cap);
        }
    }
    if(!p || p->error_count || !p->output || !p->output_len){
        printf("error|%.100s",p && p->error_count?p->errors[0].error:"no output");return 0;
    }
    printf("ok|%d|%d|%d|",p->instruction_count,p->output_len,copy!=NULL);
    for(int i=0;i<p->attribute_count;i++)printf("%d.%d ",p->attributes[i].usage,p->attributes[i].index);
    printf("|");
    for(int i=0;i<p->output_count;i++)printf("%d.%d ",p->outputs[i].usage,p->outputs[i].index);
    printf("|");
    for(int i=0;i<p->uniform_count;i++)printf("%d.%d.%d ",p->uniforms[i].type,p->uniforms[i].index,p->uniforms[i].array_count);
    printf("|");
    for(int i=0;i<p->sampler_count;i++)printf("%d.%d ",p->samplers[i].type,p->samplers[i].index);
    MOJOSHADER_freeParseData(p);free(copy);return 0;
}
"""
(build/'translate.c').write_text(src,encoding='utf-8')
vc=Path(r"C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat")
files=' '.join('"'+str(mojo/f)+'"' for f in args['MOJO'])
flags=' '.join(args['MOJO_FLAGS']).replace('-D','/D')
cmd=f'call "{vc}" >NUL && cl.exe /nologo /TC /std:c11 /O1 /utf-8 /W0 /D_CRT_SECURE_NO_WARNINGS /I"{mojo}" /I"{host}/runtime" {flags} translate.c {files} /Fe:translate.exe'
with (build/'compile.txt').open('wb') as of:
    status=subprocess.run(cmd,cwd=build,shell=True,stdout=of,stderr=subprocess.STDOUT)
if status.returncode:raise SystemExit(read(build/'compile.txt')[-1350:])
def test(buf):
    result=subprocess.run([str(build/'translate.exe')],input=buf,capture_output=True,check=True,timeout=10).stdout.decode('utf8')
    cells=result.split('|')
    if cells[0]!='ok':return dict(status=result[:106])
    return dict(status='ok',instructions=int(cells[1]),glsl_bytes=int(cells[2]),ctab=int(cells[3]),
                **{k:tuple(sorted(v.split())) for k,v in zip(('inputs','outputs','uniforms','samplers'),cells[4:])})
def shader(data,pos):
    end=pos+4
    while end-pos<65536:
        token=struct.unpack_from('<I',data,end)[0]
        end+=4
        if token==0xffff:return bytes(data[pos:end])
        end+=4*((token>>16)&0x7fff if token&0xffff==0xfffe else (token>>24)&15)
    raise ValueError('No end token')
def main():
    glob=(ROOT/'generated/input/ds2-globals.bin').read_bytes()
    magic,base,sz,entry,parts=struct.unpack_from('<8sIIII',glob)
    cursor=52+struct.unpack_from('<I',glob,48)[0]*20
    mem=bytearray(sz)
    for i in range(parts):
        rva,n=struct.unpack_from('<II',glob,cursor)
        mem[rva:rva+n]=glob[cursor+8:cursor+8+n]
        cursor+=8+n
    delta=next(p['patch'] for p in obj(V/'additional-patches.json') if p['filename']=='src/Addresses.hpp')
    text='\n'.join(update(read(SRC/'Addresses.hpp'),delta))
    table={k:int(a,16) for k,a in re.findall(r'/\*\s*(\w+)\s*\*/\s*\{\s*\w+\s*,\s*(0x[\da-fA-F]+)\s*\}',text)}
    fixes=read(SRC/'Features/Fixes/FixVertexNormals.cpp')
    calls=re.findall(r'ReplaceVertexShader\((?:addr_ShaderTable \+ (0x[\dA-Fa-f]+)|GetAddress\(Addr::(\w+)\)), g_(\w+)\);',fixes)
    assert len(calls)==5
    report=[]
    for disp,sym,name in calls:
        slot=table[sym or 'ShaderTable']+int(disp or '0',16)-base
        slots=struct.unpack_from('<4I',mem,slot)
        assert len(set(slots))==1
        stock=shader(mem,slots[0]-base)
        hdr=read(SRC/('Shaders/'+name+'.hpp'))
        patched=bytes(int(t,16) for t in re.findall(r'0x([\da-fA-F]{2})\b',hdr))
        assert stock[:4]==patched[:4]==b'\x00\x03\xfe\xff' and shader(patched,0)==patched
        a,b=test(stock),test(patched)
        row=dict(name=name,stock=a['status'],candidate=b['status'],stock_ops=a.get('instructions'),
            candidate_ops=b.get('instructions'),stock_ctab_fallback=a.get('ctab'),candidate_ctab_fallback=b.get('ctab'))
        for field in ('inputs','outputs','uniforms','samplers'):
            row['same_'+field]=(a[field]==b[field]) if field in a and field in b else None
        print(name,list(row.values())[1:])
        report.append(row)
    dump('shader-translator.csv',report)
if __name__=='__main__':main()
