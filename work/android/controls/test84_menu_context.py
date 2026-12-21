"""Exercise the menu-driven policy and both Android touch profiles on the host."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ANDROID = ROOT / "work/android/controls"


JAVA = r'''
package io.github.ds2port;

import static io.github.ds2port.SomLayout.*;

public final class MenuLayoutTest extends TouchTest {
    private static java.lang.reflect.Field screen;

    private static void unarmed(boolean dv) {
        init(dv);
        g.s[6]=0;
        java.util.Arrays.fill(g.s,8,17,0);
        tick(32);
        ok(!pad.openingMinimal,"an unarmed actor uses the gameplay layout");
    }

    private static void escape(boolean dv)throws Exception {
        unarmed(dv);
        event(0,0,350,735);
        event(2,0,350,550);
        event(5,1,1650,490);
        ok(g.ly>0,"forward starts");
        g.s[0]=0;
        for(int i=0;i<3;i++){
            tick(4000);
            ok(!pad.openingMinimal&&g.ly>0,"long missing sample preserves the same moving contact");
            float before=g.x;
            event(2,1,1710+i*65,490);
            ok(g.x>before,"right contact still turns");
        }
        g.s[0]=1;g.s[1]=0x40000000;
        g.menuNative=2;
        tick(4000);
        ok(!pad.openingMinimal&&g.ly>0,"script freeze without a pause screen keeps gameplay");
        g.s[1]=0;g.menuNative=1;
        tick(32);
        ok(!pad.openingMinimal&&g.ly>0,"recovery keeps the original contact");
        event(6,1,1840,490);
        event(1,0,350,550);
        ok(g.ly==0,"release still ends movement");

        g.s[0]=0;tick(32);
        event(0,0,q.x[USE],q.y[USE]);
        g.s[0]=1;tick(32);
        event(1,0,q.x[USE],q.y[USE]);
        ok((g.buttons&4096)==0&&g.lt==0,"a finger begun while blind does not interact or aim on recovery");
    }

    private static void actualMenus(boolean dv)throws Exception {
        init(dv);
        g.menuNative=5;
        tick(32);
        ok(pad.openingMinimal,"frontend wins even with a leftover live actor");
        g.menuNative=1;g.s[0]=0;
        tick(4000);
        ok(pad.openingMinimal,"no gameplay was seen after leaving the frontend");
        g.s[0]=1;tick(32);
        ok(!pad.openingMinimal,"first live actor enters gameplay");

        g.s[0]=0;tick(32);
        hit(RIG);
        hit(PAUSE);
        ok((g.buttons&16)!=0,"RIG still gives explicit Pause during a sample gap");
        tick(32);
        ok(!pad.openingMinimal,"sending Start alone does not prove the pause screen opened");
        g.menuNative=10;g.s[0]=1;
        tick(32);
        ok(pad.openingMinimal,"SP10 pause wins despite a live actor");
        g.menuNative=2;
        tick(3200);
        ok(pad.openingMinimal,"paused child pages keep menu controls after the root hides");
        g.menuNative=1;g.s[0]=0;
        tick(32);
        ok(!pad.openingMinimal,"resume restores gameplay even before player sampling");

        g.menuNative=4;tick(32);
        ok(pad.openingMinimal,"returning to frontend clears the gameplay latch");
        g.menuNative=1;tick(3200);
        ok(pad.openingMinimal,"old gameplay is not reused for the next launch");

        g.s[0]=1;tick(32);
        for(int pane=1;pane<=3;pane++){
            g.s[4]=pane;tick(32);
            ok(screen.getInt(pad)==pane,"a fresh facility replaces gameplay immediately");
            g.s[0]=0;tick(3200);
            ok(screen.getInt(pad)==pane&&!pad.openingMinimal,"a facility does not turn into the opening menu on a lost sample");
            g.s[0]=1;g.s[4]=0;tick(32);
            ok(screen.getInt(pad)==0,"a fresh facility exit restores gameplay");
        }
    }

    public static void main(String[] args)throws Exception {
        poll=SomPad.class.getDeclaredMethod("poll");poll.setAccessible(true);
        screen=SomPad.class.getDeclaredField("screen");screen.setAccessible(true);
        for(boolean dv:new boolean[]{false,true}){
            int before=checks;
            escape(dv);actualMenus(dv);
            System.out.println("PASS "+(checks-before)+" menu-driven checks for "+(dv?"DV":"SomJs"));
        }
    }
}
'''

STUB = '''
    int menuNative=1;
    int nativeMenuLayout(int livePane,int previous){
        int entered=previous&2, layout;
        if((menuNative&4)!=0)layout=1;
        else if((menuNative&8)!=0||(previous&4)!=0&&(menuNative&1)==0)layout=entered|5;
        else layout=livePane>=0||entered!=0?2:1;
        return layout|(menuNative<<8);
    }
'''

HEADER = r'''
#pragma once
#include <stdint.h>
uint32_t word(uint32_t);
uint8_t byte(uint32_t);
#define MEM32 word
#define MEM8 byte
int void_vm_readable(uint32_t,uint32_t);
void void_log(const char *,...);
'''

NATIVE = r'''
#include <assert.h>
#include <stdio.h>
#include "ds2_menu_context.c"

static unsigned logic, ready, frontend_object, frontend_flag, manager, pause_request, pause_class;
static unsigned save_class;
uint32_t word(uint32_t at)
{
    switch(at){
    case 0x0204d414: return logic;
    case 0x0201c0e4: return ready ? 0x100000 : 32;
    case 0x100038: return frontend_flag ? 4 : 0;
    case 0x02089c38: return frontend_object;
    case 0x02089c3c: return manager ? 0x120000 : 0;
    case 0x120ca0: return pause_class ? 0x01b384b0 : 0;
    case 0x130000: return save_class;
    case 0x130004: return 0x01b5c9e0;
    default: assert(0); return 0;
    }
}
uint8_t byte(uint32_t at){assert(at==0x120ec6);return pause_request;}
int void_vm_readable(uint32_t at,uint32_t bytes)
{
    return (at==0x100000&&bytes==0x3c)||(at==0x120000&&bytes==0xec7)||
           ((at==0x130000||at==0x130004)&&bytes==4);
}
void void_log(const char *format,...){(void)format;}

int main(void)
{
    unsigned state=ds2_touch_context(-1,0);
    assert(state&TOUCH_SHOW_MENU);
    ready=1;frontend_object=1;frontend_flag=1;logic=2;
    ds2_game_menu_tick();
    state=ds2_touch_context(0,state);
    assert((state&7)==TOUCH_SHOW_MENU && (state>>8)==(GAME_RUNNING|FRONTEND_OPEN));
    frontend_flag=0;ds2_game_menu_tick();
    assert(ds2_touch_context(-1,state)&TOUCH_SHOW_MENU);
    state=ds2_touch_context(0,state);
    assert((state&7)==TOUCH_ENTERED_GAMEPLAY);
    for(unsigned i=0;i<2000;i++)assert(!(ds2_touch_context(-1,state)&TOUCH_SHOW_MENU));
    logic=1;ds2_game_menu_tick();
    assert((ds2_touch_context(-1,state)&7)==TOUCH_ENTERED_GAMEPLAY);
    manager=1;pause_request=1;ds2_game_menu_tick();
    assert(!(ds2_touch_context(-1,state)&TOUCH_SHOW_MENU));
    pause_class=1;ds2_game_menu_tick();
    state=ds2_touch_context(0,state);
    assert((state&7)==(TOUCH_SHOW_MENU|TOUCH_ENTERED_GAMEPLAY|TOUCH_OPENED_PAUSE));
    pause_request=0;ds2_game_menu_tick();
    assert(ds2_touch_context(-1,state)&TOUCH_SHOW_MENU);
    logic=2;ds2_game_menu_tick();
    state=ds2_touch_context(-1,state);
    assert((state&7)==TOUCH_ENTERED_GAMEPLAY);

    logic=1;ds2_game_menu_tick();
    ds2_game_save_page_event(0x130000,0x17);
    assert((ds2_touch_context(-1,state)>>8)==GAME_PAUSED);
    save_class=0x01b385e8;ds2_game_save_page_event(0x130000,0x19);
    assert((ds2_touch_context(-1,state)>>8)==GAME_PAUSED);
    save_class=0x01b5c9e0;ds2_game_save_page_event(0x130000,0x17);
    state=ds2_touch_context(-1,state);
    assert((state>>8)==(GAME_PAUSED|SAVE_PAGE_OPENING));
    assert((state&7)==TOUCH_ENTERED_GAMEPLAY);
    ds2_game_save_page_event(0x130004,0x19);
    assert((ds2_touch_context(-1,state)>>8)==(GAME_PAUSED|SAVE_PAGE_OPENING));
    ds2_game_save_page_event(0x130000,0x19);
    state=ds2_touch_context(-1,state);
    assert((state>>8)==(GAME_PAUSED|SAVE_PAGE_READY));
    assert((state&7)==TOUCH_ENTERED_GAMEPLAY);
    ds2_game_save_page_event(0x130000,0x1f);
    assert((ds2_touch_context(-1,state)>>8)==(GAME_PAUSED|SAVE_PAGE_OPENING));
    ds2_game_save_page_event(0x130000,0x100);
    state=ds2_touch_context(-1,state);
    assert((state>>8)==GAME_PAUSED && (state&7)==TOUCH_ENTERED_GAMEPLAY);

    ds2_game_save_page_event(0x130000,0x19);
    logic=2;ds2_game_menu_tick();
    assert((ds2_touch_context(-1,state)>>8)==GAME_RUNNING);

    ds2_game_save_page_event(0x130000,0x17);
    logic=1;
    frontend_flag=1;ds2_game_menu_tick();
    state=ds2_touch_context(0,state);
    assert((state&7)==TOUCH_SHOW_MENU && (state>>8)==(GAME_PAUSED|FRONTEND_OPEN));
    frontend_object=0;manager=0;ds2_game_menu_tick();
    assert(ds2_touch_context(-1,state)&TOUCH_SHOW_MENU);
    puts("PASS native context: frontend, scripted stop, pause, save opening, ready and return");
}
'''


def java_probe(temporary, source_directory=ROOT/"work/build/d84/t1/src", fixture_java=JAVA):
    source = ANDROID / "test81_dv_feedback.py"
    runner = "__file__ = " + repr(str(source)) + "\n" + source.read_text(encoding="utf-8")
    fixture = temporary / "MenuLayoutTest.java"
    fixture.write_text(fixture_java, encoding="utf-8")
    runner = runner.replace("void setOpeningMinimal(boolean enabled){}",
                            "boolean openingMinimal; void setOpeningMinimal(boolean enabled){openingMinimal=enabled;}")
    runner = runner.replace('    touch = dest / "TouchTest.java"',
                            '    harness = harness.replace("class GameActivity {", "class GameActivity {"+'+repr(STUB)+')\n'
                            '    touch = dest / "TouchTest.java"')
    runner = runner.replace('HERE/"tests/DVFeedbackTest.java"', repr(str(fixture)))
    runner = runner.replace('io.github.ds2port.DVFeedbackTest', 'io.github.ds2port.MenuLayoutTest')
    subprocess.run([sys.executable,"-B","-c",runner,str(source_directory),str(temporary)],
                   cwd=ANDROID,env=dict(os.environ,PYTHONIOENCODING="utf-8"),check=True)


def native_probe(temporary):
    (temporary/"host.h").write_text(HEADER,encoding="utf-8")
    (temporary/"policy.c").write_text(NATIVE,encoding="utf-8")
    source=ROOT/"work/host/ds2_menu_context.c"
    (temporary/source.name).write_bytes(source.read_bytes())
    wsl=["wsl.exe","-d","Debian","--"]
    path=subprocess.check_output(wsl+["wslpath","-a",temporary.as_posix()],text=True).strip()
    subprocess.run(wsl+["cc","-std=c11","-Wall","-Wextra","-Werror",path+"/policy.c","-o",path+"/policy"],check=True)
    subprocess.run(wsl+[path+"/policy"],check=True)


if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="menu-layout-",dir=HERE) as directory:
        native_probe(Path(directory))
        java_probe(Path(directory))
