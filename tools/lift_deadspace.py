"""Lift deadspace2.exe to C for the android-win32-d3d9-host, following the Batman port's lift_arkham.py.

Inputs: inputs/game/deadspace2.exe (user's own file, never committed) and
config/deadspace2.functions.json (the disasm32 catalog as pointer seeds).
Output: generated/deadspace2/functions_XXXX.c + functions.h, generated/dispatch.c,
generated/modules.inc and a report with the dispatch entries.
"""
import argparse
import bisect
import hashlib
import json
import struct
import sys
import time
from pathlib import Path

import pefile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'ext' / 'x86-recomp-lifter' / 'tools'))

from lift_game import (collect_functions, emit_dispatch, emit_functions,  # noqa: E402
                       analyze_pe, build_iat_map)


def code_address(pe, address):
    section = pe.get_section_by_rva(address - pe.OPTIONAL_HEADER.ImageBase)
    return section is not None and bool(section.Characteristics & 0x20000000)


def metadata_roots(pe):
    base = pe.OPTIONAL_HEADER.ImageBase
    roots = {base + e.address for e in getattr(
        getattr(pe, 'DIRECTORY_ENTRY_EXPORT', None), 'symbols', [])
        if not e.forwarder and code_address(pe, base + e.address)}
    for block in getattr(pe, 'DIRECTORY_ENTRY_BASERELOC', []):
        for relocation in block.entries:
            if relocation.type != 3:
                continue
            section = pe.get_section_by_rva(relocation.rva)
            if section is None or section.Characteristics & 0x20000000:
                continue
            raw = pe.get_data(relocation.rva, 4)
            if len(raw) != 4:
                continue
            pointer = struct.unpack('<I', raw)[0]
            if code_address(pe, pointer):
                roots.add(pointer)
    load_config = getattr(pe, 'DIRECTORY_ENTRY_LOAD_CONFIG', None)
    if load_config:
        table = getattr(load_config.struct, 'SEHandlerTable', 0)
        count = getattr(load_config.struct, 'SEHandlerCount', 0)
        if count and count < 1000000:
            raw = pe.get_data(table - base, count * 4)
            if len(raw) == count * 4:
                for (rva,) in struct.iter_unpack('<I', raw):
                    if code_address(pe, base + rva):
                        roots.add(base + rva)
    tls = getattr(pe, 'DIRECTORY_ENTRY_TLS', None)
    if tls and tls.struct.AddressOfCallBacks:
        table = tls.struct.AddressOfCallBacks - base
        for index in range(1024):
            raw = pe.get_data(table + index * 4, 4)
            if len(raw) != 4:
                break
            address = struct.unpack('<I', raw)[0]
            if not address:
                break
            if code_address(pe, address):
                roots.add(address)
    return roots


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--max-entries', type=int, default=250000)
    args = parser.parse_args()

    spec = json.loads((ROOT / 'config' / 'modules.json').read_text())['modules'][0]
    source = ROOT / 'inputs' / 'game' / spec['file']
    raw = source.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != spec['sha256']:
        raise SystemExit(f'SHA-256 mismatch for {source}')

    catalog_path = ROOT / 'config' / f'{spec["name"]}.functions.json'
    document = json.loads(catalog_path.read_text())
    rows = document.get('functions', [])
    starts = {row['address'] for row in rows}

    pe = pefile.PE(str(source))
    roots = metadata_roots(pe)
    pe.close()
    print(f'{spec["name"]}: {len(roots)} metadata roots, {len(rows)} catalog entries',
          flush=True)

    directory = ROOT / 'generated' / spec['name']
    directory.mkdir(parents=True, exist_ok=True)
    started = time.time()
    info, imports, decoder, functions, rejected = collect_functions(
        source, [], (), label=spec['file'], compact=True, max_entries=args.max_entries,
        pointer_entries=roots | starts)
    print(f'collected {len(functions)} functions ({len(rejected)} rejected) '
          f'in {time.time() - started:.0f}s', flush=True)

    report = emit_functions(directory, imports, decoder, functions,
                            label=spec['file'], header_name='functions.h',
                            chunk_prefix='functions')
    report.update(status='GENERATED', module=spec['file'], original_sha256=digest, image_sha256=digest,
                  metadata_roots=len(roots), rejected_entries=rejected,
                  dispatch_entries=[hex(a) for a in sorted(functions)])
    (directory / 'report.json').write_text(json.dumps(report, indent=1), encoding='utf-8')

    emit_dispatch(ROOT / 'generated' / 'dispatch.c', sorted(functions),
                  [f'{spec["name"]}/functions.h'])
    (ROOT / 'generated' / 'modules.inc').write_text(
        '{"%s", "%s", %su, 1, 0},\n' % (spec['file'], spec['file'], spec['base']),
        encoding='utf-8')
    print(f'emitted {len(functions)} functions to {directory}', flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
