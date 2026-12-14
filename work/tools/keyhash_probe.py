"""Probe how the PC build derives BIGH keys (asset name hashes).

The BIGH index stores a 32-bit key per file. If any printable string in the
executable hashes to a key that exists in the user's original packs, that hash
is the name-to-key function, which lets the port reproduce the original lookup
path. Read-only: the exe and the packs are only read.
"""
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXE = ROOT / 'inputs' / 'game' / 'deadspace2.exe'
DAT_NAMES = ['DS2DAT0.DAT', 'DS2DAT1.DAT', 'DS2DAT6.DAT',
             'DS2DAT7.DAT', 'DS2DAT8.DAT', 'DS2DAT9.DAT']


def load_keys():
    keys = {}
    for name in DAT_NAMES:
        path = ROOT / 'inputs' / 'game' / name
        with path.open('rb') as f:
            header = f.read(16)
            magic, raw, count, index_end = struct.unpack('>4s4sII', header)
            assert magic == b'BIGH'
            rows = list(struct.iter_unpack('>III', f.read(12 * count)))
        for off, size, key in rows:
            keys.setdefault(key, []).append((name, off, size))
    return keys


def strings(data, min_len=4):
    out = []
    current = bytearray()
    for byte in data:
        if 32 <= byte < 127:
            current.append(byte)
        else:
            if len(current) >= min_len:
                out.append(bytes(current).decode('ascii'))
            current.clear()
    if len(current) >= min_len:
        out.append(bytes(current).decode('ascii'))
    return out


def fnv1a(s):
    h = 0x811C9DC5
    for b in s.encode('latin1'):
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return h


def fnv1(s):
    h = 0x811C9DC5
    for b in s.encode('latin1'):
        h = ((h * 0x01000193) & 0xFFFFFFFF) ^ b
    return h


def djb2(s):
    h = 5381
    for b in s.encode('latin1'):
        h = ((h * 33) + b) & 0xFFFFFFFF
    return h


def djb2_xor(s):
    h = 5381
    for b in s.encode('latin1'):
        h = ((h * 33) ^ b) & 0xFFFFFFFF
    return h


def sdbm(s):
    h = 0
    for b in s.encode('latin1'):
        h = (b + (h << 6) + (h << 16) - h) & 0xFFFFFFFF
    return h


def oat(s):
    h = 0
    for b in s.encode('latin1'):
        h = (h + b) & 0xFFFFFFFF
        h = (h + (h << 10)) & 0xFFFFFFFF
        h ^= h >> 6
    h = (h + (h << 3)) & 0xFFFFFFFF
    h ^= h >> 11
    h = (h + (h << 15)) & 0xFFFFFFFF
    return h


HASHES = {
    'crc32': lambda s: zlib.crc32(s.encode('latin1')) & 0xFFFFFFFF,
    'fnv1a': fnv1a,
    'fnv1': fnv1,
    'djb2': djb2,
    'djb2_xor': djb2_xor,
    'sdbm': sdbm,
    'oat': oat,
}


def sdbm_bytes(data):
    h = 0
    for byte in data:
        h = (byte + ((h << 6) & 0xFFFFFFFF) + ((h << 16) & 0xFFFFFFFF) - h) & 0xFFFFFFFF
    return h


def focused_report(keys):
    """Look at the sdbm candidates and prove they name real pack entries."""
    data = EXE.read_bytes()
    text = strings(data, 4)
    hits = []
    for value in text:
        for variant, payload in (('raw', value.encode('latin1')),
                                 ('lower', value.lower().encode('latin1'))):
            key = sdbm_bytes(payload)
            if key in keys:
                hits.append((value, variant, key))
    unique = {}
    for value, variant, key in hits:
        unique.setdefault(value, (variant, key))
    print(f'sdbm name hits: {len(unique)}')
    for value, (variant, key) in list(unique.items())[:12]:
        print(f'  {value!r} -> 0x{key:08x} entries={keys[key]}')
    # Read the first bytes of each matched payload from the pack.
    for value, (variant, key) in list(unique.items())[:6]:
        name, off, size = keys[key][0]
        with (ROOT / 'inputs' / 'game' / name).open('rb') as f:
            f.seek(off)
            payload = f.read(min(64, size))
        printable = ''.join(chr(c) if 32 <= c < 127 else '.' for c in payload)
        print(f'  payload {value!r} {name}@{off} size={size}: {payload[:32].hex()} | {printable[:40]}')
    return unique


def main():
    keys = load_keys()
    key_set = set(keys)
    data = EXE.read_bytes()
    candidates = strings(data, 4)
    print(f'executable strings: {len(candidates)}, BIGH keys: {len(key_set)}', flush=True)
    focused_report(keys)

    variants = {}
    for text in candidates:
        for name, value in (
            ('raw', text),
            ('lower', text.lower()),
            ('backslash', text.replace('/', '\\')),
            ('lower_backslash', text.lower().replace('/', '\\')),
        ):
            variants.setdefault(name, []).append(value)

    hits_total = 0
    for variant, values in variants.items():
        for hash_name, func in HASHES.items():
            matches = []
            for value in values:
                if func(value) in key_set:
                    matches.append(value)
            if matches:
                hits_total += len(matches)
                print(f'MATCH hash={hash_name} variant={variant} count={len(matches)}')
                for value in matches[:5]:
                    print('   ', value, '->', hex(func(value)))

    # Also test whether keys are hashes of the file names themselves.
    for hash_name, func in HASHES.items():
        matches = [v for v in candidates if v.upper().endswith('.DAT') and func(v) in key_set]
        if matches:
            print(f'DAT-name match {hash_name}: {matches[:3]}')

    if not hits_total:
        print('no name hash matched any BIGH key with the tested algorithms')
    return 0


if __name__ == '__main__':
    sys.exit(main())
