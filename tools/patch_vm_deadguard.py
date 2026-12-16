"""Remove the retired R19 experiment from an old generated tree; safe after a new lift."""
from pathlib import Path

file = Path(__file__).resolve().parents[1] / 'generated/deadspace2/functions_0046.c'
lines = file.read_bytes().splitlines(keepends=True)
clean = [s for s in lines if b'void_vm_ctx_barrier' not in s
         and b'host workaround: VM dispatch on poisoned context' not in s
         and b'host workaround: poisoned VM context at call site' not in s]
if len(clean) != len(lines):
    file.write_bytes(b''.join(clean))
print('Removed obsolete markers:', len(lines)-len(clean))
