"""Run the host CTAB lookup against embedded DS2 shader metadata, offline.

In a Visual Studio x64 developer shell, run python -B work/tests/test_ctab.py.
The PC image is read as data. Only the renderer's C lookup is executed.
"""
from pathlib import Path
import struct
import subprocess

root = Path(__file__).resolve().parents[2]
build = root/'work/build/ctab-tests'
build.mkdir(parents=True,exist_ok=True)
host = (root/'ext/android-win32-d3d9-host/host/d3dx9.c').read_text(encoding='utf8')
def between(first, last):
    start = host.index(first)
    return host[start:host.index(last, start)]

code = r'''
#include <assert.h>
#include <stdint.h>
#include <string.h>
#include <stdio.h>
typedef int void_com_object;
static uint8_t pool[1024*1024];
#define GPTR(i) (&pool[(i)])
#define MEM32(i) (*(uint32_t*) GPTR(i))
#define MEM16(i) (*(uint16_t*) GPTR(i))
#define FOURCC(a,b,c,d) (0x44485443u)
static uint32_t void_galloc(uint32_t n) { assert(n < sizeof(pool)/2); return sizeof(pool)/2; }
static int void_vm_readable(uint32_t a, uint32_t n) {return a<sizeof(pool) && n<=sizeof(pool)-a;}
'''
code += between('/* ====================================================== constant tables */','static void ct_destroy')
code += between('static void ct_fill_desc','COM_METHOD(ct, GetConstantDesc')
code += r'''
int main(void) {
    FILE *f=fopen("cases.bin","rb");
    uint32_t size; int tested=0, found=0, unlit=0;
    assert(f);
    while (fread(&size,4,1,f)==1) {
        ctable_t table={0}, *t=&table;
        t->blob=4096; t->size=size;
        assert(size>28 && size<sizeof(pool)/2-t->blob);
        assert(fread(GPTR(t->blob),size,1,f)==1);
        t->count=MEM32(t->blob+12);
        ct_build_handles(t);
        assert(ct_lookup(t,"_missing_")==-1);
        for(int i=0;i<t->count;++i) {
            assert(ct_lookup(t,ct_name(t,i))==i);
            uint32_t info=ct_info(t,i), root=ct_type(t,i);
            if (MEM16(root)!=5 || MEM16(root+8)!=1 || MEM16(info+4)!=2) continue;
            uint32_t base=MEM16(info+6), list=t->blob+MEM32(root+12);
            for(uint32_t j=0;j<MEM16(root+10) && base<MEM16(info+6)+MEM16(info+8);++j) {
                const char *field=(const char *)GPTR(t->blob+MEM32(list+8*j));
                char key[384]; snprintf(key,sizeof key,"%s.%s",ct_name(t,i),field);
                int id=ct_lookup(t,key);
                assert(id>=t->count && id<t->total);
                assert(ct_child(t,i,field,0)==id && ct_child(t,i,NULL,j)==id);
                assert(ct_handle_index(t,t->handles+8*id)==id);
                memcpy(GPTR(512),key,strlen(key)+1);
                assert(ct_handle_index(t,512)==id);
                ct_fill_desc(t,id,1024);
                assert(MEM32(1024+8)==base && MEM32(1024+12)>0);
                assert(strcmp((const char*)GPTR(MEM32(1024)),field)==0);
                if (!strcmp(key,"pB.mColorScale") && base==16) ++found;
                if (!strcmp(key,"scales.colorScale") || !strcmp(key,"ib.K0_randomFirstFrameMultiplier")) ++unlit;
                base+=MEM32(1024+12); ++tested;
            }
        }
    }
    assert(found>0 && unlit>0);
    printf("OK %d shader fields, %d pB.mColorScale at c16, %d other scale/animation blocks\n",tested,found,unlit);
    fclose(f);
    return 0;
}
'''
data = (root/'inputs/game/deadspace2.exe').read_bytes()
count = 0
with (build/'cases.bin').open('wb') as out:
    offset = 0
    while True:
        offset = data.find(b'CTAB\x1c\0\0\0', offset+1)
        if offset<0:
            break
        token, = struct.unpack_from('<I',data,offset-4)
        if token & 65535 != 65534:
            continue
        length = ((token>>16)-1)*4
        assert 28<=length<=65536
        out.write(struct.pack('<I',length))
        out.write(data[offset+4:offset+4+length])
        count+=1
assert count>0
(build/'ctab.c').write_text(code,encoding='utf8')
subprocess.run(['cl.exe','/nologo','/std:c11','/utf-8','/D_CRT_SECURE_NO_WARNINGS','ctab.c'],cwd=build,check=True)
subprocess.run([build/'ctab.exe'],cwd=build,check=True)
print('Read',count,'CTABs')