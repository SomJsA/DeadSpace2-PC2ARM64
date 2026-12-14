"""Lift one closed function of the real PC build (the asset-name hash) to C.

The function at 0x007423C0 is a leaf: it takes one `const char*` on the stack,
walks it with sdbm (h = h * 65599 + tolower(c)) and returns the 32-bit key in
EAX. It calls nothing and imports nothing, so it can be lifted exactly and run
on ARM64 without any Windows service.
"""
import json
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LIFTER = ROOT / 'reference' / 'x86-recomp-lifter'
sys.path.insert(0, str(LIFTER))
sys.path.insert(0, str(LIFTER / 'tools'))
sys.path.insert(0, str(LIFTER / 'reference' / 'pcrecomp'))

from tools.pe.pe_analyze import analyze_pe, build_iat_map  # noqa: E402
import lift_game  # noqa: E402


def main():
    address = 0x007423C0
    exe = ROOT / 'inputs' / 'game' / 'deadspace2.exe'
    raw = exe.read_bytes()
    info = analyze_pe(str(exe))
    imports = build_iat_map(info)
    decoder = lift_game.BoundedDisassembler(raw, info.image_base, info.sections)
    function = decoder.disassemble_function(address, imports)
    lift_game.complete_eh_owner(decoder, function, imports)
    instructions = sorted({i.address: i for b in function.blocks.values()
                           for i in b.instructions}.values(),
                          key=lambda i: i.address)
    lifter = lift_game.CheckedLifter(iat_map=imports, lifted={address},
                                     precise_sbb=True, precise_carry=True)
    body = lift_game.lift_function_linear(
        lifter, 'sub_007423C0', instructions, set(function.blocks), address,
        indirect_targets=function.jump_targets, eh_resume=function.eh_resume)

    out_dir = ROOT / 'work' / 'build' / 'aot'
    out_dir.mkdir(parents=True, exist_ok=True)
    # The generated body is written verbatim; only the runtime header include
    # is added so the file is a complete translation unit.
    (out_dir / 'keyhash_body.c').write_text(
        '#include "recomp_types.h"\n\n' + body, encoding='utf-8')
    summary = {
        'function_va': hex(address),
        'instructions': len(instructions),
        'first': hex(instructions[0].address),
        'last': hex(instructions[-1].end_address - 1),
        'bytes': instructions[-1].end_address - instructions[0].address,
        'calls_to': sorted(hex(a) for a in function.calls_to),
        'traps': body.count('void_lift_trap('),
        'lines': body.count('\n'),
        'body_sha256': hashlib.sha256(body.encode('utf-8')).hexdigest(),
        'body_file': str(out_dir / 'keyhash_body.c'),
    }
    import pefile
    pe = pefile.PE(str(exe))
    source = pe.get_data(address - info.image_base, summary['bytes'])
    summary['source_sha256'] = hashlib.sha256(source).hexdigest()
    summary['source_hex'] = source.hex()
    (out_dir / 'keyhash_lift.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps(summary, indent=2))
    print('--- body (first 80 lines) ---')
    print('\n'.join(body.splitlines()[:80]))


if __name__ == '__main__':
    main()
