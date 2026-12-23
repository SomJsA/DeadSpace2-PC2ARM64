"""Build the Android QTE candidate that keeps gameplay input through actor gaps."""

from pathlib import Path
import sys

import build_qte_hold_variants as base

ORIGINAL_PATCH = None

def patch_gap(src, variant):
    ORIGINAL_PATCH(src, variant)
    pad = src / "SomPad.java"
    base.replace(
        pad,
        """        if(keepingGameplay){
            if(screen!=0)return new Contact(NONE,x,y);
            if(q.touch(RIG,x,y))return new Contact(RIG,x,y);
            if((expanded||q.pauseAlways)&&q.touch(PAUSE,x,y))return new Contact(PAUSE,x,y);
            return new Contact(x<q.w/2?WALK:LOOK,x,y);
        }
""",
        """        if(keepingGameplay&&screen!=0)return new Contact(NONE,x,y);
""",
    )
    base.replace(pad, "if(screen==0&&!keepingGameplay){", "if(screen==0){")
    base.replace(pad, "if(keepingGameplay||f.noSnapshot){", "if(f.noSnapshot){")
    base.replace(pad, "f.noSnapshot=keepingGameplay;", "f.noSnapshot=keepingGameplay&&screen!=0;")
    base.replace(
        src / "MainActivity.java",
        'title.setText("DeadSpace2Port   ·   R0.9.1 · QTE mode-aware test");',
        'title.setText("DeadSpace2Port   ·   R0.9.1 · QTE input-gap test");',
    )


def main():
    root = (base.R / "work/build/qte-hold-gap").resolve()
    root.mkdir(parents=True, exist_ok=True)
    global ORIGINAL_PATCH
    ORIGINAL_PATCH = base.patch_java
    base.patch_java = patch_gap
    try:
        base.build_variant("mode-aware-gap", "mode-aware", "0.85.1-qte-input-gap-test", 72, root)
    finally:
        base.patch_java = ORIGINAL_PATCH


if __name__ == "__main__":
    main()
