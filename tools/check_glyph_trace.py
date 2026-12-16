"""Check a real DS2 text draw from the Android coordinator's log.

The first six font indices must describe two triangles forming a textured
quad. Tests position and UV layout independently from the Android overlay.
"""
import math
from pathlib import Path
import re
import sys


def batches(path):
    header = re.compile(r"\[ds2-glyph\] f(\d+) count=(\d+).*?stride=(\d+).*?off=(\d+)")
    vertex = re.compile(r"\[ds2-glyph\] id=(\d+) xyz=(\S+) rgba=([0-9A-Fa-f]{8}) uv=(\S+)")
    rows = []
    key = None
    with path.open(encoding="utf-8", errors="replace") as lines:
        for line in lines:
            if h := header.search(line):
                key = tuple(map(int,h.groups()))
                rows = []
            elif key and (v := vertex.search(line)):
                rows.append((int(v[1]), *map(float, v[2].split(",")), int(v[3],16), *map(float, v[4].split(","))))
                if len(rows)==6:
                    yield key,rows
                    rows = []
                    key = None


def valid(key, rows):
    if key[2]!=24 or key[3]%16 or len({r[0] for r in rows})!=4:
        return False
    if not all(math.isfinite(x) for r in rows for x in r):
        return False
    if any(not (0 <= r[5] <= 1 and 0 <= r[6] <= 1) for r in rows):
        return False
    for start in (0, 3):
        a,b,c = rows[start:start+3]
        for x,y in ((1,2),(5,6)):
            area=(b[x]-a[x])*(c[y]-a[y])-(b[y]-a[y])*(c[x]-a[x])
            if abs(area)<1e-7:
                return False
    return True


if __name__ == "__main__":
    results = {key[1]:valid(key,rows) for key,rows in batches(Path(sys.argv[1]))}
    expected = (60,54,36,48,66,78)
    print("Menu glyphs",sum(bool(results.get(n)) for n in expected),"/6 valid batches")
    print("Invalid", [n for n in expected if results.get(n) is False],
          "Missing", [n for n in expected if n not in results])
    sys.exit(0 if all(results.get(n) for n in expected) else 1)
