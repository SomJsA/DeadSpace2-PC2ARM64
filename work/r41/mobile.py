from pathlib import Path
D=Path(__file__).parent
def install(files,extra,G,H):
    # Verify the PC getter and two inlined readers, then verify the common
    # call in CheckEnterTube and GetNearbyTubeMarker. Do not fall back to
    # the unrelated interaction in the following two members.
    for part,anchors in {
        360:('0x0086A170: mov edx, dword ptr [ecx + 0x3f8]', '0x0086A181: mov eax, dword ptr [ecx + 0x3f4]'),
        361:('0x00870C50: mov ecx, dword ptr [esi + 0x3f8]', '0x00870C5F: mov ecx, dword ptr [esi + 0x3f4]'),
        363:('0x00875201: mov eax, dword ptr [esi + 0x3f8]', '0x00875212: mov ecx, dword ptr [esi + 0x3f4]'),
        478:tuple(f'0x{pc:08X}: call 0x86a170' for pc in (0xe9f4a3,0xe9f623,0xea1939,0xea1977))
    }.items():
        local=(G/f'functions_{part:04d}.c').read_text()
        for anchor in anchors:assert anchor in local,anchor
    # The two pairs of list handlers are equivalent but dispatched separately.
    # Include both the workbench selector and category transitions.
    # Preserve original menu events and their refresh actions. The input is
    # one normal transition, not a series of key presses. Change only the
    # assignment in its directional handler. Keep the native shop clamp.
    for part,dispatch in (
        (363,[(0x875370,4),(0x875390,4),(0x8756a0,4),(0x8756c0,4),(0x8753c0,11),(0x875400,11),(0x875440,11),(0x875480,11)]),
        (484,[(0xeb3c40,8),(0xeb3c80,8)]),
        (488,[(0xec4fa0,8),(0xec4fd0,8)])):
        f=G/f'functions_{part:04d}.c'
        text=files.get(f) or f.read_text()
        for addr,page in dispatch:
            first=text.index(f'void sub_{addr:08X}(void) {{')
            end=text.find('\nvoid sub_',first+5)
            if end<0:end=len(text)
            piece=text[first:end]
            marker=f'L_{addr:08X}:\n'
            assert piece.count(marker)==1,hex(addr)
            if page==8:
                assert 'L_00EB3AC0:' in piece
                done='goto L_00EB3AC0;'
            else:
                assert 'RECOMP_REGS_OUT(); return;' in piece
                done='esp += 4; { RECOMP_REGS_OUT(); return; }'
            call='{ extern int som_direction(unsigned,unsigned,unsigned); if(som_direction(ecx,%d,%d)){ %s } }'%(
                  6 if page==8 else 5,page,done)
            text=text[:first]+piece.replace(marker,marker+'    '+call+'\n')+text[end:]
        files[f]=text
    f=G/'functions_0626.c'
    text=files.get(f) or f.read_text()
    pat='L_013E2CF0:\n'
    assert text.count(pat)==1
    files[f]=text.replace(pat,pat+'    { extern void som_tick(unsigned,unsigned); som_tick(ecx,0x013E2CF0); }\n')
    extra['som.inc']=(D/'som.inc').read_bytes()
    files[H/'files.c']+='\n#include "som.inc"\n'
    files[H/'android_main.c']+="""
extern void som_read(unsigned *);
JNIEXPORT void JNICALL PORT_JNI(GameActivity,nativeSom)(JNIEnv *env,jobject self,jintArray data){
    (void)self;
    if(!data||(*env)->GetArrayLength(env,data)!=220)return;
    unsigned out[220];som_read(out);
    (*env)->SetIntArrayRegion(env,data,0,220,(const jint*)out);
}
extern int som_focus(unsigned *,unsigned,unsigned);
JNIEXPORT jboolean JNICALL PORT_JNI(GameActivity,nativeFocus)(JNIEnv *env,jobject self,jintArray data,jint goal,jint top){
    (void)self;
    if(!goal) return som_focus(NULL,0,0);
    if(!data||(*env)->GetArrayLength(env,data)!=220||goal<1||top<0)return JNI_FALSE;
    unsigned in[41];(*env)->GetIntArrayRegion(env,data,0,41,(jint*)in);
    if((*env)->ExceptionCheck(env))return JNI_FALSE;
    return som_focus(in,(unsigned)goal,(unsigned)top)?JNI_TRUE:JNI_FALSE;
}
extern void void_input_mouse_wheel(int);
JNIEXPORT void JNICALL PORT_JNI(GameActivity,nativeWheel)(JNIEnv *env,jobject self,jint delta){
    (void)env;(void)self;
    if(delta==-1||delta==1)void_input_mouse_wheel(120*delta);
}
"""

    # MarkerPatch FontScaling on the supplied PC revision. Keep both original
    # comparisons and all surrounding instructions. Disable only the four
    # scalar clamps and scale before layout and drawing consume the values.
    for part,sites in [(432,[(0xB90138,1),(0xB9016A,1)]),(442,[(0xBB8801,2),(0xBB8830,2)])]:
        f=G/f'functions_{part:04d}.c'
        text=files.get(f) or f.read_text()
        for i,(pc,reg) in enumerate(sites):
            old=f'    _xmm[0] = _xmm[{reg}]; /* 0x{pc:08X}: movaps xmm0, xmm{reg} */'
            end=f'L_{pc+3:08X}:\n'
            assert text.count(old)==text.count(end)==1,(part,pc)
            text=text.replace(old,'    if (!som_font_enabled()) '+old.strip())
            text=text.replace(end,end+f'    _xmm[0].f32[0] = som_font_apply(_xmm[0].f32[0], {i+2*(part==442)});\n')
        files[f]='extern int som_font_enabled(void);\nextern float som_font_apply(float,unsigned);\n'+text
