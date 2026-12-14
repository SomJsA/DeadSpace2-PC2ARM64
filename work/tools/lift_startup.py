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

    seeds = [(entry, 0)]
    extra_file = args.out / 'extra_targets.txt'
    if extra_file.exists():
        for line in extra_file.read_text(encoding='utf-8').splitlines():
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            seeds.append((int(line, 16), 0))
    queue = deque(seeds)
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

    # Tables the host harness needs: IAT slots with their Windows names, and the
    # address -> lifted body map used by the guest dispatcher.
    header = args.out / 'startup_tables.h'
    header.write_text(
        '#pragma once\n#include <stdint.h>\n'
        '#ifdef __cplusplus\nextern "C" {\n#endif\n'
        'typedef struct { uint32_t iat; const char* dll; const char* name; uint32_t arg_bytes; } RecompImport;\n'
        'typedef struct { uint32_t address; void (*fn)(void); } RecompEntry;\n'
        'extern const RecompImport g_recomp_imports[];\n'
        'extern const unsigned g_recomp_import_count;\n'
        'extern const RecompEntry g_recomp_dispatch[];\n'
        'extern const unsigned g_recomp_dispatch_count;\n'
        'extern const uint32_t g_recomp_x87_functions[];\n'
        'extern const unsigned g_recomp_x87_count;\n'
        '#ifdef __cplusplus\n}\n#endif\n',
        encoding='utf-8')
    import sys as _sys
    _sys.path.insert(0, str(LIFTER / 'reference' / 'pcrecomp' / 'tools' / 'pe'))
    from stdcall_argc import ArgcResolver as _ArgcResolver

    _argc = _ArgcResolver()
    unknown_args = []

    def _arg_bytes(dll, name):
        try:
            count = _argc.lookup(dll, name)
        except Exception:  # noqa: BLE001 - unknown imports are reported, not fatal
            count = None
        if count is None:
            unknown_args.append(f'{dll}!{name}')
            return 0
        return count * 4

    rows = [f'    {{0x{iat:08X}u, "{dll}", "{name}", {_arg_bytes(dll, name)}u}},'
            for iat, (dll, name) in sorted(imports.items())]
    entries = [f'    {{0x{address:08X}u, sub_{address:08X}}},'
               for address in sorted(functions)]
    import re as _re
    x87 = []
    for chunk in sorted(generated.glob('*.c')):
        text = chunk.read_text(encoding='utf-8')
        for m in _re.finditer(r'void (sub_[0-9A-F]{8})\(void\) \{(.*?)\n\}\n', text, _re.S):
            if any(x in m.group(2) for x in ('_st[', 'g_st_i64', '_fpu_cmp', 'fp_xch')):
                x87.append(int(m.group(1)[4:], 16))
    x87.sort()
    (args.out / 'startup_tables.c').write_text(
        '#include "startup_tables.h"\n#include "generated/recomp_funcs.h"\n\n'
        'const RecompImport g_recomp_imports[] = {\n' + '\n'.join(rows) + '\n};\n'
        f'const unsigned g_recomp_import_count = {len(rows)};\n\n'
        'const RecompEntry g_recomp_dispatch[] = {\n' + '\n'.join(entries) + '\n};\n'
        f'const unsigned g_recomp_dispatch_count = {len(entries)};\n\n'
        'const uint32_t g_recomp_x87_functions[] = {\n'
        + '\n'.join(f'    0x{a:08X}u,' for a in x87) + '\n};\n'
        f'const unsigned g_recomp_x87_count = {len(x87)};\n',
        encoding='utf-8')

    meta = {
        'entry': f'0x{entry:08X}',
        'image_base': f'0x{info.image_base:08X}',
        'functions': len(functions),
        'stats': {k: v for k, v in stats.items() if k != 'sources'},
        'sources': stats['sources'],
        'imports': {'0x%08X' % k: list(v) for k, v in imports.items()},
        'unknown_arg_bytes': unknown_args,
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
