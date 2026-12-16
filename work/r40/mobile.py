from pathlib import Path
D=Path(__file__).parent
def install(files,extra,G,H):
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
extern void void_input_mouse_wheel(int);
JNIEXPORT void JNICALL PORT_JNI(GameActivity,nativeWheel)(JNIEnv *env,jobject self,jint delta){
    (void)env;(void)self;
    if(delta==-1||delta==1)void_input_mouse_wheel(120*delta);
}
"""
