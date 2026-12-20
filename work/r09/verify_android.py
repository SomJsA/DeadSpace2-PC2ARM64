"""Replay menu handling and the new flight gestures against the signed build's Java sources."""

from pathlib import Path
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "work/android/controls"))
import test84_menu_context as base


FLIGHT = r'''
    private static void flight(boolean dv) {
        init(dv);
        ok(q.followGround,"new profile follows ground");
        q.map[3]=4;
        g.s[5]=1;tick(45);
        float x=q.x[USE],y=q.y[USE];
        event(0,0,x,y);event(2,0,x-110,y);
        SomArt.labels.clear();pad.onDraw(new android.graphics.Canvas());
        ok(SomArt.labels.contains("Heal")&&!SomArt.labels.contains("Reload"),"linked flight cross labels the ground action");
        event(1,0,x-110,y);
        ok(g.keys['Q']&&!g.keys['R'],"linked airborne left swipe dispatches heal");
        tick(350);

        q.followGround=false;
        q.flightMap[2]=6;
        event(0,0,x,y);event(2,0,x-110,y);
        SomArt.labels.clear();pad.onDraw(new android.graphics.Canvas());
        ok(SomArt.labels.contains("Reload")&&!SomArt.labels.contains("Heal"),"independent flight cross labels its own action");
        event(1,0,x-110,y);
        ok(g.keys['R']&&!g.keys['Q'],"independent airborne left swipe reloads");
        tick(180);

        q.flightMap[0]=12;
        drag(USE,0,-110);
        ok(g.ry==-32767,"independent flight bindings can recenter");
        tick(180);
        g.s[5]=0;tick(45);
        drag(USE,-110,0);
        ok(g.keys['Q']&&!g.keys['R'],"independent flight edits leave ground heal intact");
        tick(180);
        event(0,0,x,y);event(2,0,x-110,y);
        g.s[5]=1;tick(45);event(1,0,x-110,y);
        ok(!g.keys['Q']&&!g.keys['R'],"takeoff cancels an unfinished ground gesture");
        q.followGround=true;
        ok(q.interactionAction(true,3)==4&&q.flightMap[2]==6,"switching back retains independent assignments");
        ok(q.interactionAction(true,0)==q.map[0]&&q.interactionAction(true,5)==q.map[5],"tap and hold stay shared");
    }

    private static void labels(boolean dv) {
        init(dv);
        hit(RIG);
        SomArt.labels.clear();pad.onDraw(new android.graphics.Canvas());
        ok(SomArt.labels.contains("Inventory")&&SomArt.labels.contains("Locator")&&SomArt.labels.contains("Pause"),
            "expanded controls use English labels");
        SomPanel facility=new SomPanel();
        ok("Confirm".equals(facility.label(5))&&"Prev".equals(facility.label(6)),"English facility labels");
        ok("Plasma Cutter".equals(itemName(1)),"English weapon cards");
        UiLang.useEnglish=false;
        SomArt.labels.clear();pad.onDraw(new android.graphics.Canvas());
        ok(SomArt.labels.contains("背包")&&SomArt.labels.contains("指路")&&SomArt.labels.contains("暂停"),"expanded controls use Chinese labels");
        ok("确认".equals(facility.label(5))&&"上页".equals(facility.label(6)),"Chinese facility labels after language switch");
        ok("切割机".equals(itemName(1)),"Chinese weapon cards");
        UiLang.useEnglish=true;
        init(dv);
        q.alpha[USE]=0;
        SomArt.labels.clear();pad.onDraw(new android.graphics.Canvas());
        ok(!SomArt.labels.contains("Interact"),"0% hides the control face and label");
        hit(USE);
        ok(g.buttons==4096,"0% preserves the interact target");
    }

'''


if __name__ == "__main__":
    marker = "    public static void main(String[] args)throws Exception {"
    assert base.JAVA.count(marker) == 1
    java = base.JAVA.replace(marker, FLIGHT + marker).replace("escape(dv);actualMenus(dv);",
                                                             "escape(dv);actualMenus(dv);flight(dv);labels(dv);")
    java = java.replace("menu-driven checks", "menu, zero-G and label checks")
    source = ROOT / "work/build/r09/android/t2/src"
    with tempfile.TemporaryDirectory(prefix="r09-flight-", dir=source.parent.parent) as folder:
        base.native_probe(Path(folder))
        base.java_probe(Path(folder), source, java)
