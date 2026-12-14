"""Lift extra guest entry points (interior labels, runtime function pointers) and
merge them into the existing module without re-emitting the 804 main chunks.

Reads config/deadspace2.extra_entries.txt (one hex VA per line), decodes every
listed entry and its direct-call closure, writes the extra chunk(s) into
generated/deadspace2/ and extends report.json + dispatch.c. Entries already in
the dispatch are re-emitted as well, so one extra chunk holds them all.
"""
import json
import sys
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'ext' / 'x86-recomp-lifter' / 'tools'))
sys.path.insert(0, str(ROOT / 'ext' / 'x86-recomp-lifter' / 'reference' / 'pcrecomp'))

from lift_game import (BoundedDisassembler, analyze_pe, build_iat_map,  # noqa: E402
                       emit_dispatch, emit_functions)

SPEC = json.loads((ROOT / 'config' / 'modules.json').read_text())['modules'][0]
SOURCE = ROOT / 'inputs' / 'game' / SPEC['file']
DIRECTORY = ROOT / 'generated' / SPEC['name']
REPORT = DIRECTORY / 'report.json'

entries_file = ROOT / 'config' / 'deadspace2.extra_entries.txt'
extras = [int(line, 16) for line in entries_file.read_text().splitlines()
          if line.strip() and not line.startswith('#')]
if not extras:
    print('no extra entries')
    raise SystemExit(0)

report = json.loads(REPORT.read_text())
known = {int(a, 16) for a in report['dispatch_entries']}
raw = SOURCE.read_bytes()
info = analyze_pe(str(SOURCE))
imports = build_iat_map(info)
decoder = BoundedDisassembler(raw, info.image_base, info.sections)

queue = deque(extras)
functions = {}
while queue:
    address = queue.popleft()
    if address in functions or not decoder.is_code_address(address):
        continue
    function = decoder.disassemble_function(address, imports)
    if function is None or not function.blocks:
        print(f'{address:#010X}: cannot decode')
        continue
    functions[address] = function
    for target in sorted(function.calls_to):
        if target not in known and target not in functions and decoder.is_code_address(target):
            queue.append(target)

if not functions:
    print('nothing to lift')
    raise SystemExit(0)
print(f'{len(functions)} extra bodies: ' +
      ', '.join(hex(a) for a in sorted(functions)[:20]) +
      (' ...' if len(functions) > 20 else ''))

for old in DIRECTORY.glob('extra_*.c'):
    old.unlink()
emitted = emit_functions(DIRECTORY, imports, decoder, functions,
                         label=SPEC['file'], header_name='extra_functions.h',
                         chunk_prefix='extra', additional_entries=sorted(known))
report['sources'] = [s for s in report['sources'] if not s.startswith('extra_')]
report['sources'].extend(emitted['sources'])
report['dispatch_entries'] = sorted(
    set(report['dispatch_entries']) | {hex(a) for a in functions}, key=lambda a: int(a, 0))
REPORT.write_text(json.dumps(report, indent=1), encoding='utf-8')

all_addresses = sorted(int(a, 16) for a in report['dispatch_entries'])
emit_dispatch(ROOT / 'generated' / 'dispatch.c', all_addresses,
              [f'{SPEC["name"]}/functions.h', f'{SPEC["name"]}/extra_functions.h'])
print(f'dispatch: {len(all_addresses)} entries; extra sources: {emitted["sources"]}')
