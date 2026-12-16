"""Check the coordinator's captured ADB logs offline. No device commands."""
from datetime import datetime
from pathlib import Path
import re
import sys


def check(folder, mode, boundary):
    data = (folder / (mode + "-full.txt")).read_text(encoding="utf-8", errors="replace")
    timeline = (folder / "timeline.txt").read_text(encoding="utf-8", errors="replace")
    starts = re.findall(r"Start proc (\d+):io\.github\.ds2port/", data)
    stops = re.findall(r"DS2Power: stop battery .*?" + boundary + r".*?preflight=true pid=(\d+)", data)
    if len(starts) != 1 or starts != stops:
        raise ValueError(f"{mode}: expected one launch and matching stop, got {len(starts)} starts, {len(stops)} stops")
    pid = starts[0]
    if f"Process io.github.ds2port (pid {pid}) has died" not in data:
        raise ValueError(f"{mode}: process termination missing")
    markers = re.findall(r"loading native game library|nativeStart|AOT globals|SDL|Vulkan|\[(?:gl|rt)\] frame", data, re.I)
    if markers:
        raise ValueError(f"{mode}: unexpected startup {markers[:3]}")
    seen = re.findall(r"^(\d{4}-\S+) " + mode + r" pidof (\S+)", timeline, re.M)
    if len(seen) < 3 or any(state != "empty" for _,state in seen):
        raise ValueError(f"{mode}: missing or nonempty PID checks")
    period = (datetime.fromisoformat(seen[-1][0]) - datetime.fromisoformat(seen[0][0])).total_seconds()
    if period < 5:
        raise ValueError(f"{mode}: PID observation too short")
    print(f"{mode}: PID {pid} stopped before native load, no game frames, {len(seen)} empty checks over {period:.1f}s")


if __name__ == "__main__":
    path = Path(sys.argv[1])
    check(path, "low", r"level=5/100")
    check(path, "hot", r"temp_dC=450")
