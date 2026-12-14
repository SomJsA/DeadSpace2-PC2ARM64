"""Keep the tracked function/symbol tables in analysis/ in sync and verifiable.

The tables are analysis metadata (addresses, names, evidence levels) copied from
handoff/reference/DS2_symbols plus this project's own lift record. Running
`--copy` refreshes them and writes analysis/manifest.json with SHA-256 digests;
`--verify` re-hashes the tracked copies and fails when anything drifted.
"""
import argparse
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REFERENCE = ROOT / 'reference' / 'DS2_symbols'
ANALYSIS = ROOT / 'analysis'

TABLES = {
    'pc_functions.tsv': 'symbols/pc_functions.tsv',
    'pc_components.tsv': 'symbols/pc_components.tsv',
    'pc_ilt.tsv': 'symbols/pc_ilt.tsv',
    'README.md': 'symbols/README.md',
    'build.py': 'symbols/build.py',
    'candidates.py': 'symbols/candidates.py',
    'verify_candidates.py': 'symbols/verify_candidates.py',
    'batch01/candidates.tsv': 'symbols/batch01/candidates.tsv',
    'batch01/constructors.tsv': 'symbols/batch01/constructors.tsv',
    'batch01/descriptors.tsv': 'symbols/batch01/descriptors.tsv',
    'batch01/first_review.tsv': 'symbols/batch01/first_review.tsv',
    'batch01/hold.tsv': 'symbols/batch01/hold.tsv',
    'batch01/README.md': 'symbols/batch01/README.md',
}

DERIVED = {
    'work/build/aot/keyhash_lift.json': 'lifted/keyhash_007423C0.json',
}

# Produced by build_catalog_summary.py; included in the manifest when present.
CATALOG = ['catalog/functions.json.gz', 'catalog/summary.json']


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as handle:
        for block in iter(lambda: handle.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def rows(path):
    path = Path(path)
    if path.suffix != '.tsv':
        return None
    with path.open('r', encoding='utf-8', errors='replace') as handle:
        return max(0, sum(1 for _ in handle) - 1)


def copy_all():
    for source_rel, target_rel in TABLES.items():
        source = REFERENCE / source_rel
        if not source.is_file():
            raise SystemExit(f'missing reference table: {source}')
        target = ANALYSIS / target_rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            os.chmod(target, 0o666)  # reference copies are read-only
        shutil.copyfile(source, target)
        os.chmod(target, 0o666)
    for source_rel, target_rel in DERIVED.items():
        source = ROOT / source_rel
        if not source.is_file():
            raise SystemExit(f'missing derived file: {source} (run the lift first)')
        target = ANALYSIS / target_rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            os.chmod(target, 0o666)
        shutil.copyfile(source, target)
        os.chmod(target, 0o666)


def manifest():
    entries = []
    for _, target_rel in sorted({**TABLES, **DERIVED}.items()):
        path = ANALYSIS / target_rel
        entries.append({
            'path': f'analysis/{target_rel}',
            'sha256': sha256(path),
            'bytes': path.stat().st_size,
            'rows': rows(path),
        })
    for target_rel in CATALOG:
        path = ANALYSIS / target_rel
        if not path.is_file():
            continue
        entries.append({
            'path': f'analysis/{target_rel}',
            'sha256': sha256(path),
            'bytes': path.stat().st_size,
            'rows': None,
        })
    return {
        'purpose': 'Function/symbol tables tracked with the project for reversibility.',
        'source': 'handoff/reference/DS2_symbols (PC export/ILT analysis, Xbox TU2 '
                  'index provenance documented in symbols/README.md) and this '
                  'project\'s own lifted-function record.',
        'executable_sha256':
            '75e7ee56e867463126a2433e0386926a921dba96498fd439db989b8b8edc4721',
        'image_base': '0x00400000',
        'entries': entries,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--copy', action='store_true', help='refresh tables and manifest')
    parser.add_argument('--verify', action='store_true', help='check tracked tables')
    args = parser.parse_args()
    if not args.copy and not args.verify:
        parser.error('choose --copy or --verify')

    if args.copy:
        copy_all()
        data = manifest()
        (ANALYSIS / 'manifest.json').write_text(
            json.dumps(data, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
        print(f'copied {len(data["entries"])} tables; wrote analysis/manifest.json')
        return 0

    data = json.loads((ANALYSIS / 'manifest.json').read_text(encoding='utf-8'))
    problems = []
    for entry in data['entries']:
        path = ROOT / entry['path']
        if not path.is_file():
            problems.append(f'missing {entry["path"]}')
            continue
        if sha256(path) != entry['sha256']:
            problems.append(f'hash mismatch {entry["path"]}')
        if entry['rows'] is not None and rows(path) != entry['rows']:
            problems.append(f'row count mismatch {entry["path"]}')
    if problems:
        for problem in problems:
            print('FAIL', problem)
        return 1
    print(f'OK: {len(data["entries"])} tracked tables match the manifest')
    return 0


if __name__ == '__main__':
    sys.exit(main())
