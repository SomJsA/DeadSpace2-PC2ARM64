"""Check DS2's title billboard inputs and raster output on a real Android trace.

Run with VOID_TRACE_FRAME=600 and VOID_TRACE_RAWVERT=1. Capture at the
title prompt. The checks intentionally exclude the separate font draw.
"""
from pathlib import Path
import math
import re
import sys

def verify(path):
    data = Path(path).read_text(encoding='utf8', errors='replace')
    blocks = data.split("[ds2-quad] gl=")[1:]
    draws = []
    for block in blocks:
        if not re.search(r"\[trace\] draw from .*? vs D47294F8 ps 820E569E ", block):
            continue
        vals = {}
        for k, cpu, gpu in re.findall(r"\[ds2-quad\] c(\d+)=\(([^)]+)\) GPU=\(([^)]+)\)", block):
            cpu = tuple(map(float, cpu.split()))
            gpu = tuple(map(float, gpu.split()))
            if len(cpu) != 4 or not all(math.isfinite(x) for x in cpu) or cpu != gpu:
                raise ValueError(f"CPU/GPU mismatch c{k}: {cpu} vs {gpu}")
            vals[int(k)] = cpu
        if any(i not in vals for i in range(26)):
            raise ValueError("Incomplete title register trace")
        if not all((vals[17][0], vals[17][1], vals[18][0])) or not any(vals[16]):
            raise ValueError(f"Empty sprite block: c16-c18={[vals[i] for i in range(16,19)]}")
        corners = re.findall(r"\[ds2-quad\] s0 idx=(\d) stride=4 off=\d+ raw=(\w{8})", block)
        if {int.from_bytes(bytes.fromhex(s)[:2],'little') for k,s in corners} != set(range(4)):
            raise ValueError(f"Missing corner indices: {corners}")
        if not re.search(r"samples passed: (?:YES|yes|[1-9])", block):
            raise ValueError("Title draw produced no raster samples, or sample count unavailable")
        draws.append(vals)
    if not draws:
        raise ValueError("Missing title draw in trace")
    print(f"OK {len(draws)} title draws, four corners, matching CPU/GPU registers, rasterized")
    print("c16..18", [draws[0][i] for i in range(16,19)])

if __name__ == "__main__":
    verify(sys.argv[1])
