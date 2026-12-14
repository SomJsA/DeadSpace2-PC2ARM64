"""Compare the C++ core's read results with the handoff reference oracle.

The C++ validator reads the real user data; this script only compares digests
and metadata. It never rewrites a result: every mismatch is reported.
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HANDOFF = ROOT / 'handoff'
EVIDENCE = ROOT / 'evidence'


def load(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def main(report_path):
    oracle = load(HANDOFF / 'oracle.json')
    external = load(HANDOFF / 'external-files.json')
    report = load(report_path)

    expected = {}
    for s in oracle['samples']:
        if s['path'].lower().endswith('.dat'):
            expected[('dat', s['path'], s['index'])] = {
                'key32': s['key32'], 'offset': s['offset'],
                'entry_size': s['entry_size'], 'length': s['length'],
                'crc32': s['crc32'], 'sha256': s['sha256']}
        else:
            expected[('vp6', Path(s['path']).name, 0)] = {
                'length': s['length'], 'sha256': s['sha256']}

    actual = {}
    for s in report['samples']:
        actual[('dat', s['path'], s['index'])] = {
            'key32': s['key32'], 'offset': s['offset'],
            'entry_size': s['entry_size'], 'length': s['length'],
            'crc32': s['crc32'], 'sha256': s['sha256']}
    for v in report['vp6']:
        actual[('vp6', v['path'], 0)] = {
            'length': 4096, 'sha256': v['prefix_sha256']}

    missing = sorted(set(expected) - set(actual))
    extra = sorted(set(actual) - set(expected))
    mismatched = []
    for key in sorted(set(expected) & set(actual)):
        if expected[key] != actual[key]:
            fields = {f: (expected[key].get(f), actual[key].get(f))
                      for f in set(expected[key]) | set(actual[key])
                      if expected[key].get(f) != actual[key].get(f)}
            mismatched.append({'sample': list(key), 'expected': expected[key],
                               'actual': actual[key], 'fields': fields})

    # Per-pack metadata from the handoff file list.
    packs = {p['path']: p for p in report['packs']}
    pack_meta = []
    for item in external:
        if not item['path'].lower().endswith('.dat'):
            continue
        got = packs.get(item['path'])
        entry = {'path': item['path'],
                 'expected': {'size': item['size'], 'entries': item['entries'],
                              'index_end': item['index_end']},
                 'actual': None, 'ok': False}
        if got:
            entry['actual'] = {'size': got['file_size'],
                               'entries': got['entry_count'],
                               'index_end': got['index_end'],
                               'duplicate_key_excess': got['duplicate_key_excess']}
            entry['ok'] = (got['file_size'] == item['size'] and
                           got['entry_count'] == item['entries'] and
                           got['index_end'] == item['index_end'])
        pack_meta.append(entry)

    total_entries = report['totals']['entries']
    total_dup = report['totals']['duplicate_key_excess']
    expected_entries = sum(i['entries'] for i in external
                           if i['path'].lower().endswith('.dat'))
    ok = (not missing and not extra and not mismatched and
          all(p['ok'] for p in pack_meta) and
          total_entries == expected_entries and
          total_dup == oracle['duplicate_key_excess'] and
          len(report['vp6']) == 63)

    summary = {
        'report': str(report_path),
        'dat_samples_expected': sum(1 for k in expected if k[0] == 'dat'),
        'dat_samples_actual': sum(1 for k in actual if k[0] == 'dat'),
        'vp6_samples_expected': sum(1 for k in expected if k[0] == 'vp6'),
        'vp6_samples_actual': sum(1 for k in actual if k[0] == 'vp6'),
        'missing': [list(k) for k in missing],
        'extra': [list(k) for k in extra],
        'mismatched': mismatched,
        'pack_metadata': pack_meta,
        'expected_entries': expected_entries,
        'actual_entries': total_entries,
        'expected_duplicate_key_excess': oracle['duplicate_key_excess'],
        'actual_duplicate_key_excess': total_dup,
        'vp6_files': len(report['vp6']),
        'vp6_ok': sum(1 for v in report['vp6'] if v['status'] == 'ok'),
        'result': 'PASS' if ok else 'FAIL',
    }
    return summary


if __name__ == '__main__':
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else EVIDENCE / 'host_validation.json'
    summary = main(path)
    EVIDENCE.mkdir(exist_ok=True)
    out = EVIDENCE / 'oracle_compare.json'
    out.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding='utf-8')
    print(f"result: {summary['result']}")
    print(f"dat samples: {summary['dat_samples_actual']}/30, vp6: {summary['vp6_files']} files, "
          f"entries: {summary['actual_entries']}, dup excess: {summary['actual_duplicate_key_excess']}")
    print(f"mismatched: {len(summary['mismatched'])}, missing: {len(summary['missing'])}, "
          f"extra: {len(summary['extra'])}, pack metadata ok: "
          f"{sum(1 for p in summary['pack_metadata'] if p['ok'])}/6")
    print(f"wrote {out}")
    sys.exit(0 if summary['result'] == 'PASS' else 1)
