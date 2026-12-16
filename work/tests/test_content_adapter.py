"""Compile only our adapters against stub guest memory, stack, and AddEpisode. No PC game execution."""
import ast
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parents[2]
src = root / "tools/patch_android_severed.py"
code = ast.parse(src.read_text(encoding="utf8"))
inserts = {n.targets[0].id:n.value.value for n in code.body
           if isinstance(n,ast.Assign) and isinstance(n.value,ast.Constant) and isinstance(n.targets[0],ast.Name)}
main = (root/"ext/android-win32-d3d9-host/host/main.c").read_text(encoding="utf8")
helpers = main[main.index("int ds2_severed_content"):main.index("int void_modules_start")]
out = root / "work/build/r32-probe"
out.mkdir(parents=True,exist_ok=True)
test=out/"TestAdapter.c"
test.write_text(r"""#include <stdint.h>
#include <stdio.h>
#include <assert.h>
#include <string.h>
#define strncasecmp _strnicmp
static uint32_t space[8192], esp=24000, last, released, calls;
#define MEM32(v) space[(v)/4]
#define GPTR(v) ((char *)space+(v))
#define PUSH32(sp,v) do{(sp)-=4; MEM32(sp)=(v);}while(0)
#define RECOMP_CALL(f) f(ecx)
#define RECOMP_FLAGS_IN() ((void)0)
#define void_log(...) ((void)0)
static uint32_t void_gstrdup(const char *s){
    last+=128; strcpy(GPTR(last),s);return last;
}
static void void_gfree(uint32_t va){assert(va>0);released++;}
""" + helpers + r"""
static void sub_00A93520(uint32_t self) {
    calls++;
    assert(MEM32(self+0x984)==1);
    assert(!strcmp(GPTR(MEM32(esp)), "Dead Space 2: Severed"));
    assert(!strcmp(GPTR(MEM32(esp+8)), "pdlc1_ch01_mng"));
    assert(!strcmp(GPTR(MEM32(esp+12)), "pdlc1_ch01_mng.str"));
    assert(!strcmp(GPTR(MEM32(esp+16)), "XONTREALPR_CB22182_E50854D_v3"));
    assert(!MEM32(esp+20) && !MEM32(esp+24) && !MEM32(esp+28));
    MEM32(self+0x984)++; esp+=32;
}
static void add(uint32_t esi) {
    uint32_t ecx;
""" + inserts["insertion"] + r"""
}
static int history(uint32_t enabled, uint32_t ms, uint32_t button) {
    uint32_t eax=240, ecx=15, ebx=button, esi=6000, edi=5;
    ds2_fix_input_history=enabled;
    MEM32(eax+esi+0x58)=3; MEM32(eax+esi+0x5c)=1; MEM32(eax+esi+0x60)=ms;
""" + inserts["history"] + r"""
    return MEM32(eax+esi+0x58)==edi;
}
int main(void) {
    uint32_t self=1000;
    MEM32(self+0x984)=1;
    add(self); assert(!calls);
    ds2_severed_content=1; add(self); add(self);
    assert(calls==1 && released==5 && MEM32(self+0x984)==2 && esp==24000);
    strcpy(GPTR(15000),"movies\\en\\Trio_FrontEnd.vp6");
    assert(ds2_intro_movie(15000)==15000);
    ds2_skip_intro=1;
    assert(ds2_intro_movie(15000)==15000+strlen(GPTR(15000)));
    strcpy(GPTR(15000),"movies/en/vt_01_01.vp6");
    assert(ds2_intro_movie(15000)==15000 && ds2_intro_movie(0)==0);
    assert(history(1,32,1) && !history(1,33,1) && !history(1,2,0) && !history(0,2,1));
    puts("PASS episode gating, no duplicate, stack and five arguments, logo isolation, 32/33 ms boundaries and button transitions");
    return 0;
}
""", encoding="utf8")
vcvars = Path(r"C:\Program Files\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat")
subprocess.run(f'call "{vcvars}" >NUL && cl.exe /nologo /TC /std:c11 /O2 /utf-8 TestAdapter.c && TestAdapter.exe',cwd=out,shell=True,check=True)
