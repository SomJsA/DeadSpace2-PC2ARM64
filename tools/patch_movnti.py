"""Patch generated lifted code: lower the six `movnti dword ptr [reg + disp], src`
non-temporal stores (trap placeholders in the original lift) to ordinary
32-bit memory stores. `movnti` has identical architectural state effects to
`mov [mem], reg32` (no flags affected); only the cache hint is dropped, which
is fine for correctness. Run after a fresh lift / before building libds2.so.
"""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent.parent
GEN = ROOT / 'generated' / 'deadspace2'
pat = re.compile(r'void_lift_trap\(0x([0-9A-F]+)u, "movnti dword ptr \[(\w+) ([+-]) (\d+)\], (\w+)"\);')
total = 0
for f in sorted(GEN.glob('functions_*.c')):
    t = f.read_text(encoding='utf-8', errors='replace')
    def repl(m):
        global total
        total += 1
        addr, reg, sign, disp, src = m.groups()
        d = int(disp) * (-1 if sign == '-' else 1)
        expr = f'{reg} + {d}' if d >= 0 else f'{reg} - {-d}'
        return f'MEM32({expr}) = {src}; /* movnti patched from trap at 0x{addr} */'
    nt = pat.sub(repl, t)
    if nt != t:
        f.write_text(nt, encoding='utf-8')
        print('patched', f.name)
print('total movnti lowered:', total)
