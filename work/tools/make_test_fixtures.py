"""Build tiny synthetic BIGH/VP6 fixtures for the on-device I/O integration test.

These files are NOT game data: they are generated from the format description in
handoff/TOOLS.md so the Storage Access Framework path in the APK can be exercised
end to end on the device. One entry carries the real key of "mpskins.lua", which
lets the lifted original hash code resolve a name to a pack entry on the phone.
"""
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'work' / 'build' / 'fixtures' / 'DS2Test'


def sdbm(text):
    h = 0
    for c in text.encode('latin1'):
        if 65 <= c <= 90:
            c += 32
        h = (h * 65599 + c) & 0xFFFFFFFF
    return h


def bigh(path, entries):
    """entries: list of (key, payload bytes)."""
    count = len(entries)
    index_end = 24 + 12 * count
    offset = index_end
    rows = []
    blobs = []
    for key, payload in entries:
        rows.append(struct.pack('>III', offset, len(payload), key))
        blobs.append(payload)
        offset += len(payload)
    total = offset
    header = struct.pack('>4s', b'BIGH') + struct.pack('<I', total) + \
        struct.pack('>II', count, index_end)
    body = b''.join(rows) + b'\x00' * (index_end - 16 - 12 * count) + b''.join(blobs)
    path.write_bytes(header + body)
    return total


def chunk(fourcc, payload):
    return fourcc + struct.pack('<I', len(payload) + 8) + payload


def vp6(path, width, height, keyframes, frames, audio=True):
    mvhd = b'vp60' + struct.pack('<HHIIII', width, height, keyframes + frames,
                                 1000, 29970, 1000)
    parts = []
    if audio:
        parts.append(chunk(b'SCHl', b'\x00' * 32))
    parts.append(chunk(b'MVhd', mvhd))
    for _ in range(keyframes):
        parts.append(chunk(b'MV0K', bytes(range(16))))
    for _ in range(frames):
        parts.append(chunk(b'MV0F', b'\x11' * 8))
    data = b''.join(parts)
    path.write_bytes(data)
    return len(data)


def main():
    if OUT.exists():
        import shutil
        shutil.rmtree(OUT)
    (OUT / 'movies' / 'en').mkdir(parents=True)

    payloads = [
        b'synthetic lua payload\n',
        b'second entry, binary \x00\x01\x02\n',
        b'third entry\n',
    ]
    keys = [sdbm('mpskins.lua'), 0x11111111, 0x22222222]
    for name in ['DS2DAT0.DAT', 'DS2DAT1.DAT', 'DS2DAT6.DAT', 'DS2DAT7.DAT',
                 'DS2DAT8.DAT', 'DS2DAT9.DAT']:
        entries = list(zip(keys, payloads))
        if name == 'DS2DAT7.DAT':
            entries.append((keys[0], b'duplicate key entry\n'))
        size = bigh(OUT / name, entries)
        print(f'{name}: {size} bytes, {len(entries)} entries')

    movies = [
        ('synthetic_a.vp6', 320, 240, 1, 2, True),
        ('synthetic_b.vp6', 640, 320, 2, 3, False),
        ('synthetic_c.vp6', 1280, 720, 1, 0, True),
    ]
    for name, width, height, keyframes, frames, audio in movies:
        size = vp6(OUT / 'movies' / 'en' / name, width, height, keyframes, frames, audio)
        print(f'movies/en/{name}: {size} bytes, {width}x{height}')
    print(f'fixtures in {OUT}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
