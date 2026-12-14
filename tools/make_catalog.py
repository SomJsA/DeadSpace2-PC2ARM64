"""Write config/deadspace2.functions.json from the committed disasm32 catalog.

The catalog is a derived analysis artifact; it is not committed, but the lift
needs its function starts as pointer seeds.
"""
import gzip
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
source = ROOT / 'analysis' / 'catalog' / 'functions.json.gz'
target = ROOT / 'config' / 'deadspace2.functions.json'

document = json.loads(gzip.open(source, 'rb').read())
rows = [{'address': f['address'], 'end': f['end'], 'size': f['size'],
         'num_blocks': f.get('num_blocks', 0),
         'num_instructions': f.get('num_instructions', 0),
         'is_thunk': f.get('is_thunk', False),
         'entry_kind': f.get('entry_kind', 'start')}
        for f in document['functions']]
target.parent.mkdir(parents=True, exist_ok=True)
target.write_text(json.dumps({'functions': rows}), encoding='utf-8')
print(f'{target}: {len(rows)} functions')
