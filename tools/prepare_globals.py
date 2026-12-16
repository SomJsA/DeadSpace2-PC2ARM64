"""Build an address-indexed DS2 initializer, without linking the PC executable."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import zlib

import pefile

ROOT = Path(__file__).resolve().parents[1]
PIN = "75e7ee56e867463126a2433e0386926a921dba96498fd439db989b8b8edc4721"


def need(ok, why):
    if not ok:
        raise ValueError(why)


def put(path, data):
    if not path.exists() or path.read_bytes() != data:
        path.write_bytes(data)


def table_ranges(pe, mapped):
    # MSVC also places non-code data in .text. Only retain the tables reached by
    # relocated jmp [reg*4 + abs] and their optional movzx byte selectors.
    base = pe.OPTIONAL_HEADER.ImageBase
    first = pe.sections[0].VirtualAddress
    end = first + pe.sections[0].SizeOfRawData
    directory = pe.OPTIONAL_HEADER.DATA_DIRECTORY[5]
    i = directory.VirtualAddress
    stop = i + directory.Size
    sites = set()
    switches = set()
    selectors = set()
    while i+8 <= stop:
        page, n = struct.unpack_from("<II", mapped, i)
        if n == 0:
            break
        need(8 <= n <= stop-i and n % 2 == 0, "invalid relocation block")
        for (word,) in struct.iter_unpack("<H", mapped[i+8:i+n]):
            if word >> 12 != 3:
                continue
            slot = page + (word & 4095)
            if not first <= slot < end-3:
                continue
            dest = struct.unpack_from("<I", mapped, slot)[0]-base
            if not first <= dest < end:
                continue
            sites.add(slot)
            if mapped[slot-3:slot-1] == b"\xff\x24" and (mapped[slot-1] & 0xc7) == 0x85:
                switches.add(dest)
            if b"\x0f\xb6" in mapped[slot-4:slot-1]:
                selectors.add(dest)
        i += n
    spans = []
    seen = set()
    for switch in sorted(switches):
        pos = switch
        if pos not in sites:
            # The CRT copy loops implement groups 1..3 and -3..-1.
            if pos+4 in sites:
                pos += 4
            elif pos-4 in sites:
                pos -= 4
            else:
                raise ValueError(hex(switch+base))
        # Backwards memmove uses negative ECX, with a base *inside* the
        # table (the last case). Include both directions for every base.
        while pos-4 in sites:
            pos -= 4
        start = pos
        while pos in sites:
            pos += 4
        count = (pos-start)//4
        need(0 < count <= 256, f"unexpected switch at {switch+base:x}")
        if pos in selectors:
            seen.add(pos)
            while pos < end and mapped[pos] < count:
                pos += 1
        spans.append((start, pos))
    need(len(switches) == 999 and len(seen) == 209, "unexpected DS2 table layout")
    combined = []
    for start, stop in sorted(spans):
        if combined and combined[-1][1] >= start:
            combined[-1] = (combined[-1][0], max(combined[-1][1],stop))
        else:
            combined.append((start, stop))
    for va in (0x1430d44, 0x14318c4):
        need(any(lo <= va-base and va-base+32 <= hi for lo,hi in combined),
             "backward copy table incomplete")
    return combined


def generate(folder):
    source = folder/"input"/"deadspace2.exe"
    raw = source.read_bytes()
    need(hashlib.sha256(raw).hexdigest() == PIN, "wrong PC input version")
    pe = pefile.PE(data=raw, fast_load=True)
    image = pe.get_memory_mapped_image()
    opt = pe.OPTIONAL_HEADER
    tables = table_ranges(pe, image)
    spans = list(tables)
    for s in pe.sections:
        if s.Name.rstrip(b"\0") in (b".rdata", b".data", b".idata", b".tls"):
            spans.append((s.VirtualAddress,s.VirtualAddress+s.SizeOfRawData))
    need(len(spans) == len(tables)+4, "missing data sections")
    entry = opt.AddressOfEntryPoint
    out = bytearray(struct.pack("<8sIIII", b"DS2AOT02", opt.ImageBase, opt.SizeOfImage, entry, len(spans)))
    for idx in (0, 1, 9):
        dd = opt.DATA_DIRECTORY[idx]
        out += struct.pack("<II", dd.VirtualAddress, dd.Size)
    # MSVC checks whether its floating-point function pointers live in a
    # read-only section before enabling them. Retain the layout, not raw offsets.
    out += struct.pack("<I", len(pe.sections))
    for section in pe.sections:
        out += struct.pack("<8sIII", section.Name, section.VirtualAddress,
                           section.Misc_VirtualSize, section.Characteristics)
    end = 0x1000
    for start, stop in spans:
        need(end <= start < stop <= opt.SizeOfImage, "invalid static span")
        need(not start <= entry < stop, "entry code in data")
        out += struct.pack("<II", start, stop-start) + image[start:stop]
        end = stop
    need(len(out) < 6_000_000 and raw not in out, "unexpected payload")
    put(folder/"input"/"ds2-globals.bin",out)
    digest = hashlib.sha256(out).hexdigest()
    inc = f'''/* Generated by tools/prepare_globals.py. AOT data SHA-256 {digest} */
#ifdef PE_TABLE_IMAGES
    {{"deadspace2.exe", NULL, {len(out)}u, 0x{zlib.crc32(out):08X}u}},
#endif
#ifdef PE_TABLE_LINKED
        LINKED(void_image_0, "input/ds2-globals.bin")
#endif
#ifdef PE_TABLE_SYMBOLS
    LINKED_SYMBOL("deadspace2.exe", void_image_0)
#endif
'''
    put(ROOT/"android/game/pe_tables.inc", inc.encode())
    print(json.dumps(dict(globals_size=len(out), sha256=digest, table_spans=len(tables),
                          table_bytes=sum(j-i for i,j in tables), x86_entry_included=False)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--generated", type=Path, default=ROOT / "generated")
    generate(parser.parse_args().generated)
