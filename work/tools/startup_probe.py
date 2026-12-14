"""Probe the PC build's startup chain: decode, lift and inventory what it needs.

Seeds from the PE entry point, closes the direct-call graph to a bounded depth,
lifts every decoded function with the checked lifter and records the imports the
chain reaches. This is the measurement that drives the Win32/CRT host work: it
says exactly which functions must be recompiled and which Windows services are
needed before the engine even starts.
"""
import argparse
import json
import sys
from collections import Counter, deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LIFTER = ROOT / 'reference' / 'x86-recomp-lifter'
sys.path.insert(0, str(LIFTER))
sys.path.insert(0, str(LIFTER / 'tools'))
sys.path.insert(0, str(LIFTER / 'reference' / 'pcrecomp'))

from tools.pe.pe_analyze import analyze_pe, build_iat_map  # noqa: E402
from capstone.x86 import X86_OP_MEM  # noqa: E402
import lift_game  # noqa: E402


def import_refs(function, imports):
    names = set()
    for block in function.blocks.values():
        for instruction in block.instructions:
            for operand in instruction.operands or ():
                if operand.type != X86_OP_MEM:
                    continue
                memory = operand.mem
                if memory.base or memory.index:
                    continue
                entry = imports.get(memory.disp & 0xFFFFFFFF)
                if entry:
                    names.add(f'{entry[0]}!{entry[1]}')
    return names


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--max-functions', type=int, default=600)
    parser.add_argument('--max-depth', type=int, default=4)
    parser.add_argument('--lift', action='store_true', default=True)
    parser.add_argument('--out', type=Path,
                        default=ROOT / 'work' / 'build' / 'aot' / 'startup_probe.json')
    args = parser.parse_args()

    exe = ROOT / 'inputs' / 'game' / 'deadspace2.exe'
    raw = exe.read_bytes()
    info = analyze_pe(str(exe))
    imports = build_iat_map(info)
    decoder = lift_game.BoundedDisassembler(raw, info.image_base, info.sections)
    entry = info.image_base + info.entry_point_rva

    queue = deque([(entry, 0)])
    seen = {}
    failures = []
    while queue and len(seen) < args.max_functions:
        address, depth = queue.popleft()
        if address in seen or address in {f[0] for f in failures}:
            continue
        function = decoder.disassemble_function(address, imports)
        if function is None or not function.blocks:
            failures.append((address, 'decode'))
            continue
        seen[address] = (function, depth)
        if depth >= args.max_depth:
            continue
        for target in sorted(function.calls_to):
            if decoder.is_code_address(target) and target not in seen:
                queue.append((target, depth + 1))

    # Lift every decoded function and record the outcome.
    lifter = lift_game.CheckedLifter(iat_map=imports, lifted=set(seen),
                                     precise_sbb=True, precise_carry=True)
    results = []
    traps = []
    lift_errors = []
    total_instructions = 0
    for address, (function, depth) in seen.items():
        lift_game.complete_eh_owner(decoder, function, imports)
        instructions = sorted({i.address: i for b in function.blocks.values()
                               for i in b.instructions}.values(),
                              key=lambda i: i.address)
        total_instructions += len(instructions)
        record = {
            'va': f'0x{address:08X}',
            'depth': depth,
            'size': function.size,
            'instructions': len(instructions),
            'calls': [f'0x{t:08X}' for t in sorted(function.calls_to)],
            'imports': sorted(import_refs(function, imports)),
        }
        try:
            body = lift_game.lift_function_linear(
                lifter, f'sub_{address:08X}', instructions,
                set(function.blocks), address,
                indirect_targets=function.jump_targets,
                eh_resume=function.eh_resume)
            record['lift'] = 'ok'
            record['traps'] = body.count('void_lift_trap(')
            if record['traps']:
                traps.append(f'0x{address:08X}')
        except Exception as exc:  # noqa: BLE001 - the probe reports, never hides
            record['lift'] = 'error'
            record['error'] = f'{type(exc).__name__}: {exc}'
            lift_errors.append(record['va'])
        results.append(record)

    imports_seen = Counter()
    for record in results:
        for name in record['imports']:
            imports_seen[name.split('!')[0]] += 1

    summary = {
        'entry': f'0x{entry:08X}',
        'decoded_functions': len(results),
        'decode_failures': [f'0x{a:08X}' for a, _ in failures][:20],
        'instructions': total_instructions,
        'lift_ok': sum(1 for r in results if r['lift'] == 'ok'),
        'lift_traps': traps[:40],
        'lift_errors': lift_errors[:40],
        'depth_histogram': dict(sorted(Counter(r['depth'] for r in results).items())),
        'dll_usage': dict(imports_seen.most_common()),
        'functions': results,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, indent=1), encoding='utf-8')
    print(f"entry {summary['entry']}: decoded {len(results)} functions, "
          f"{total_instructions} instructions")
    print(f"lift ok {summary['lift_ok']}/{len(results)}, traps {len(traps)}, "
          f"errors {len(lift_errors)}")
    print('depth histogram:', summary['depth_histogram'])
    print('DLLs reached:', ', '.join(f'{k}({v})' for k, v in imports_seen.most_common()))
    for error in lift_errors[:5]:
        print('  lift error at', error)
    print('wrote', args.out)
    return 0


if __name__ == '__main__':
    sys.exit(main())
