"""Offline regression for the two QTE/hold-interaction Android variants."""

from pathlib import Path
import sys
import tempfile

import test_hold_interact as base


GROUNDED_CHECKS = r'''
    static final int A_BIT=4096, L3_BIT=64, USE=SomLayout.USE;
    static void holdTarget(int token){g.s[21]=token;g.s[22]=0;tick(32);}
    static void useDown(){event(0,0,q.x[USE],q.y[USE]);}
    static void useUp(){event(1,0,q.x[USE],q.y[USE]);}
    static void exerciseHold(boolean dv){
        init(dv);holdTarget(1);useDown();tick(350);
        ok(g.buttons==A_BIT&&g.holdDowns==1,"grounded target holds A");
        useUp();ok(g.buttons==0&&g.holdUps==1,"grounded release clears A");

        init(dv);useDown();tick(350);
        ok(g.buttons==A_BIT&&g.holdDowns==1,"QTE fallback holds A without nearby token");
        useUp();ok(g.buttons==0&&g.holdUps==1,"QTE fallback releases A");

        init(dv);useDown();tick(40);useUp();
        ok(g.buttons==A_BIT,"short grounded tap remains A");tick(160);ok(g.buttons==0,"short tap expires");

        init(dv);holdTarget(2);useDown();tick(350);ok(g.buttons==A_BIT,"transition test starts held A");
        g.s[5]=1;tick(32);ok(g.buttons==0&&g.holdUps==1,"gravity transition releases A");useUp();

        init(dv);g.s[5]=1;tick(32);useDown();tick(480);useUp();
        ok(g.buttons==L3_BIT,"zero-G long press remains takeoff");
    }
'''


def fixture_for(source, grounded):
    checks = GROUNDED_CHECKS if grounded else base.CHECKS
    checks = checks.replace(
        'holdTarget(39,2);useDown();held(1,"recognized target takes priority in zero-G");useUp();ok(g.buttons==0,"floating release");',
        'holdTarget(39,2);useDown();tick(480);useUp();ok(g.buttons==L3_BIT,"zero-G keeps takeoff mapping");',
    )
    checks = checks.replace(
        'holdTarget(31,2);\n        useDown();held(1,"known target starts on down");',
        'holdTarget(31,2);\n        useDown();tick(350);held(1,"known target holds after threshold");',
    )
    if grounded:
        checks = checks.replace(
            'useDown();tick(450);ok(g.buttons==0,"ordinary long press still waits");useUp();ok(g.buttons==L3_BIT,"ordinary long press uses takeoff mapping");',
            'useDown();tick(450);held(1,"grounded long press holds A");useUp();ok(g.buttons==0,"grounded long press releases A");',
        )
    fixture = base.TEST.replace("    public static void main(", checks + "\n    public static void main(")
    fixture = fixture.replace(
        'int before=checks;run(dv);',
        '''int before=checks;run(dv);
            System.out.println("PASS save controls for "+(dv?"DV":"SomJs"));
            exerciseHold(dv);''',
    )
    fixture = fixture.replace('" real TouchPad checks for "', '" qte-hold + save checks for "')
    with tempfile.TemporaryDirectory(prefix="qte-hold-", dir=base.HERE) as temporary:
        print(base.run(source, Path(temporary), fixture_code=fixture, game_stub=base.STUB + base.EXTRA_GAME))


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[2] not in {"mode-aware", "grounded"}:
        raise SystemExit("usage: test_qte_hold_variants.py <src> <mode-aware|grounded>")
    fixture_for(Path(sys.argv[1]), sys.argv[2] == "grounded")
