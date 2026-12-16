"""Check the game's XInput polling on the walk/run/right-stick test and a gameplay log."""
from pathlib import Path
import math
import re
import sys

poll = re.compile(r"\[ds2-pad\] poll buttons=([0-9a-fA-F]+) lt=\d+ rt=\d+ left=(-?\d+),(-?\d+) right=(-?\d+),(-?\d+)")

def check(path, menu):
    state = 0
    kinds = []
    pending = False
    for line in Path(path).read_text(errors='replace',encoding='utf8').splitlines():
        if 'auto sprint=' in line:
            pending = 'sprint=true' in line
            if pending:
                state = 1
            elif state == 2:
                state = 3
        match = poll.search(line)
        if not match:
            continue
        buttons = int(match[1],16)
        lx,ly,rx,ry = map(int,match.groups()[1:])
        left,right = math.hypot(lx,ly), math.hypot(rx,ry)
        if left==right==buttons==0:
            if state==3:
                kinds.append("release")
                state=0
            else:
                kinds.append("idle")
        elif 8192 < left < 25000 and not buttons and not right:
            kinds.append("walk")
        elif state==1 and pending and left>=32766 and buttons & 0x100:
            kinds.append("sprint")
            state=2
        elif not left and not buttons and right>8192:
            kinds.append("right")
    expected = ["walk","idle","sprint","release","right","idle"] if menu else ["sprint","release"]
    remaining=iter(kinds)
    if not all(kind in remaining for kind in expected):
        raise ValueError(f"{path}: missing sequence {expected}, saw {kinds[:20]}")
    print(f"{path}: XInput confirmed {' -> '.join(expected)}")

def dual(path):
    stage = 0
    sequences = []
    for line in Path(path).read_text(errors="replace",encoding="utf8").splitlines():
        match = poll.search(line)
        if not match:
            continue
        buttons = int(match[1],16)
        lx,ly,rx,ry = map(int,match.groups()[1:])
        sprint = (buttons & 0x100) and math.hypot(lx,ly)>=32766
        if sprint and abs(rx)>3000:
            axes=(lx,ly,rx,ry)
            stage=1
        elif stage==1 and sprint and (rx,ry)==(0,0):
            stage=2
        elif not any((buttons,lx,ly,rx,ry)):
            if stage==2:
                sequences.append(axes)
            stage=0
    if not sequences:
        raise ValueError(f"{path}: no sprint+look -> sprint -> neutral observed")
    print(f"{path}: {len(sequences)} dual-stick gesture(s) with independent release {sequences[:6]}")

if __name__=="__main__":
    if sys.argv[1]=="--dual":
        dual(sys.argv[2])
    else:
        check(sys.argv[1], True)
        for path in sys.argv[2:]:
            check(path, False)
