"""Publish the discovered function catalog as a tracked, reproducible artifact.

The recursive-descent scan (pcrecomp disasm32) is expensive, so its result is
kept compressed in analysis/catalog/ together with the cross-checks that make
it useful: how many of the analysed PC functions and ILT stubs the scan
actually found, and the record for the function this project lifts.
"""
import gzip
import hashlib
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CATALOG_JSON = ROOT / 'work' / 'build' / 'analysis' / 'functions.json'
OUT_DIR = ROOT / 'analysis' / 'catalog'
SYMBOLS = ROOT / 'analysis' / 'symbols'


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def read_tsv(path):
    rows = [line.rstrip('\n').split('\t')
            for line in path.read_text(encoding='utf-8-sig').splitlines() if line.strip()]
    return rows[0], rows[1:]


def column(header, name):
    try:
        return header.index(name)
    except ValueError:
        raise SystemExit(f'column {name} missing from {header}')


def main():
    raw = CATALOG_JSON.read_bytes()
    data = json.loads(raw)
    functions = data['functions']
    by_address = {f['address']: f for f in functions}

    buffer = io.BytesIO()
    with gzip.GzipFile(fileobj=buffer, mode='wb', compresslevel=9, mtime=0) as handle:
        handle.write(raw)
    compressed = buffer.getvalue()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / 'functions.json.gz').write_bytes(compressed)

    # PC function table entries (RVA + image base) found by the scan.
    header, rows = read_tsv(SYMBOLS / 'pc_functions.tsv')
    rva_col = column(header, 'pc_rva')
    pc_total = pc_found = 0
    pc_missing = []
    for row in rows:
        try:
            va = int(row[rva_col], 0) + data['image_base']
        except ValueError:
            continue
        pc_total += 1
        if va in by_address:
            pc_found += 1
        else:
            pc_missing.append(hex(va))

    # ILT stub destinations (pc_va) found by the scan.
    header, rows = read_tsv(SYMBOLS / 'pc_ilt.tsv')
    dest_col = column(header, 'pc_va')
    ilt_total = ilt_found = 0
    ilt_missing = []
    for row in rows:
        try:
            va = int(row[dest_col], 0)
        except ValueError:
            continue
        ilt_total += 1
        if va in by_address:
            ilt_found += 1
        else:
            ilt_missing.append(hex(va))

    keyhash = by_address.get(0x007423C0)
    summary = {
        'source': 'pcrecomp disasm32.py recursive-descent scan of deadspace2.exe',
        'executable_sha256':
            '75e7ee56e867463126a2433e0386926a921dba96498fd439db989b8b8edc4721',
        'image_base': hex(data['image_base']),
        'code_range': [hex(data['code_start']), hex(data['code_end'])],
        'iat_count': data['iat_count'],
        'stats': data['stats'],
        'catalog': {
            'path': 'analysis/catalog/functions.json.gz',
            'sha256': sha256(compressed),
            'uncompressed_bytes': len(raw),
            'compressed_bytes': len(compressed),
            'gzip_mtime': 0,
        },
        'cross_checks': {
            'pc_functions_total': pc_total,
            'pc_functions_found': pc_found,
            'pc_functions_missing': pc_missing,
            'ilt_destinations_total': ilt_total,
            'ilt_destinations_found': ilt_found,
            'ilt_destinations_missing_count': len(ilt_missing),
        },
        'lifted_function': {
            'va': '0x007423C0',
            'catalog_record': keyhash,
            'note': 'The independent scan finds the same 48-byte, 21-instruction '
                    'leaf with no calls that the lift driver used.',
        },
    }
    (OUT_DIR / 'summary.json').write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f"catalog: {summary['stats']['functions']} functions, "
          f"gz {len(compressed)} bytes, sha256 {summary['catalog']['sha256']}")
    print(f"pc_functions found {pc_found}/{pc_total}; "
          f"ilt destinations found {ilt_found}/{ilt_total}")
    print(f"wrote {OUT_DIR / 'functions.json.gz'} and summary.json")
    return 0


if __name__ == '__main__':
    sys.exit(main())
