"""Apply default arguments to DS2 settings lookups, preserving any user values."""
from pathlib import Path
import sys

root = Path(sys.argv[1]) / "deadspace2"
updates = [
    ("0034", "eax", "00434CB3", "1280", "01AACB40"),
    ("0034", "ecx", "00434CC4", "720", "01AACB30"),
    ("0076", "eax", "00434CB3", "1280", "01AACB40"),
    ("0076", "ecx", "00434CC4", "720", "01AACB30"),
    ("0549", "0", "010B4E04", "1", "01B75D64"),
]
for unit, old, addr, value, key in updates:
    file = root / f"functions_{unit}.c"
    source = file.read_text(encoding="utf8")
    arg = f"PUSH32(esp, {old}); /* 0x{addr}: push {old} */"
    new = f"PUSH32(esp, {value}); /* Android fallback at {addr} */"
    expect = chr(10) + f"    PUSH32(esp, 0x{key}u);"
    copies = 3 if unit == "0076" else 1
    if source.count(new + expect) == copies:
        continue
    if source.count(arg + expect) != copies:
        raise ValueError(f"review settings fallback {addr} in {file}")
    file.write_bytes(source.replace(arg + expect, new + expect).encode())
print("Android settings fallbacks verified")
