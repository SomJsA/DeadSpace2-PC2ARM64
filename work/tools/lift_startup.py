"""Emit the lifted startup chain as C modules plus a dispatch table.

Seeds from the PE entry and closes the direct-call graph to a bounded depth
(the same selection as startup_probe.py), then writes per-chunk C files, the
header and the dispatch table into work/build/aot/startup/. Libraries, the guest
memory/import runtime and the harness live outside this generated directory.
"""
import argparse
import json
import sys
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LIFTER = ROOT / 'reference' / 'x86-recomp-lifter'
sys.path.insert(0, str(LIFTER))
sys.path.insert(0, str(LIFTER / 'tools'))
sys.path.insert(0, str(LIFTER / 'reference' / 'pcrecomp'))

from tools.pe.pe_analyze import analyze_pe, build_iat_map  # noqa: E402
import lift_game  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--max-functions', type=int, default=207)
    parser.add_argument('--max-depth', type=int, default=4)
    parser.add_argument('--out', type=Path,
                        default=ROOT / 'work' / 'build' / 'aot' / 'startup')
    args = parser.parse_args()

    exe = ROOT / 'inputs' / 'game' / 'deadspace2.exe'
    raw = exe.read_bytes()
    info = analyze_pe(str(exe))
    imports = build_iat_map(info)
    decoder = lift_game.BoundedDisassembler(raw, info.image_base, info.sections)
    entry = info.image_base + info.entry_point_rva

    queue = deque([(entry, 0)])
    functions = {}
    while queue and len(functions) < args.max_functions:
        address, depth = queue.popleft()
        if address in functions:
            continue
        function = decoder.disassemble_function(address, imports)
        if function is None or not function.blocks:
            continue
        functions[address] = function
        if depth >= args.max_depth:
            continue
        for target in sorted(function.calls_to):
            if decoder.is_code_address(target) and target not in functions:
                queue.append((target, depth + 1))

    generated = args.out / 'generated'
    generated.mkdir(parents=True, exist_ok=True)
    stats = lift_game.emit_functions(generated, imports, decoder, functions,
                                     label='startup', header_name='recomp_funcs.h',
                                     chunk_prefix='startup')
    lift_game.emit_dispatch(args.out / 'dispatch_table.c', sorted(functions),
                            ['generated/recomp_funcs.h'])

    meta = {
        'entry': f'0x{entry:08X}',
        'image_base': f'0x{info.image_base:08X}',
        'functions': len(functions),
        'stats': {k: v for k, v in stats.items() if k != 'sources'},
        'sources': stats['sources'],
        'imports': {'0x%08X' % k: list(v) for k, v in imports.items()},
    }
    (args.out / 'startup_meta.json').write_text(json.dumps(meta, indent=1),
                                                encoding='utf-8')
    print(f"emitted {len(functions)} functions -> {generated}")
    print(f"traps in {len(stats['functions_containing_traps'])} functions")
    print(f"chunks: {len(stats['sources'])}")
    print('wrote', args.out / 'dispatch_table.c')
    return 0


if __name__ == '__main__':
    sys.exit(main())
