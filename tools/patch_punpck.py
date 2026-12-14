"""Replace punpck{l,h}{dq,wd} xmm,xmm traps in the generated C with the lane interleave.

The checked lift (lift32_sse.py of this lifter revision) implements MMX punpck and the
128-bit qdq forms but traps the 32/16-bit XMM forms. The semantics are plain lane
interleaving; this script rewrites only the trap lines, leaving every other body byte
identical so the build cache stays warm.
"""
import re
from pathlib import Path

ROOT = Path(r'F:\DS2-Android-DSH')
GENERATED = ROOT / 'generated' / 'deadspace2'

TRAP = re.compile(
    r'void_lift_trap\(0x([0-9A-F]+)u, "punpck([lh])(dq|wd) xmm(\d+), xmm(\d+)"\);')


def expansion(half, size, dst, src):
    base = 0 if half == 'l' else (2 if size == 'dq' else 4)
    if size == 'dq':
        return ('{ xmm_t _s = _xmm[%d], _d = _xmm[%d]; '
                '_xmm[%d].u32[0] = _d.u32[%d]; _xmm[%d].u32[1] = _s.u32[%d]; '
                '_xmm[%d].u32[2] = _d.u32[%d]; _xmm[%d].u32[3] = _s.u32[%d]; }'
                % (src, dst, dst, base, dst, base, dst, base + 1, dst, base + 1))
    parts = []
    for j in range(4):
        parts.append('_xmm[{d}].u16[{e}] = _d.u16[{b}]; _xmm[{d}].u16[{o}] = _s.u16[{b}];'
                     .format(d=dst, e=2 * j, o=2 * j + 1, b=base + j))
    return '{ xmm_t _s = _xmm[%d], _d = _xmm[%d]; %s }' % (src, dst, ' '.join(parts))


total = 0
for path in sorted(GENERATED.glob('functions_*.c')):
    text = path.read_text(encoding='utf-8')
    if 'punpck' not in text:
        continue
    count = len(TRAP.findall(text))
    if not count:
        continue
    updated = TRAP.sub(lambda m: expansion(m.group(2), m.group(3),
                                           int(m.group(4)), int(m.group(5))), text)
    path.write_text(updated, encoding='utf-8')
    total += count
    print(f'{path.name}: {count}')
print(f'{total} punpck traps rewritten')
