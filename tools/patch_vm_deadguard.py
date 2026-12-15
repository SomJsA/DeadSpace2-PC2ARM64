"""Workaround for a late script/VM callback invoked on an engine-poisoned context.

After the opening in-engine sequence the game dispatches a hashed-opcode VM
handler (guest 0x406BC2 / body 0x436760) with ecx = 0xDEAD0000 (freed/poisoned
context).  The handler immediately dereferences esi+8 -> SIGSEGV at 0xdead0018.
Bail out through the function's own normal early-return epilogue instead of
touching the dead context.  Purely a defensive workaround for the AOT build;
run after a fresh lift / before building libds2.so.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
f = ROOT / 'generated' / 'deadspace2' / 'functions_0046.c'
t = f.read_text(encoding='utf-8', errors='replace')
anchor = '''    PUSH32(esp, esi); /* 0x00436766: push esi */
    esi = ecx; /* 0x00436767: mov esi, ecx */
    /* test MEM8(esi + 0x8), 2 */ /* 0x00436769: test byte ptr [esi + 8], 2 */'''
repl = '''    PUSH32(esp, esi); /* 0x00436766: push esi */
    esi = ecx; /* 0x00436767: mov esi, ecx */
    if ((esi & 0xFFFF0000u) == 0xDEAD0000u) goto L_0043695C; /* host workaround: VM dispatch on poisoned context */
    /* test MEM8(esi + 0x8), 2 */ /* 0x00436769: test byte ptr [esi + 8], 2 */'''
if 'VM dispatch on poisoned context' not in t:
    if anchor not in t:
        raise SystemExit('anchor not found in functions_0046.c')
    t = t.replace(anchor, repl, 1)
    print('entry guard patched', f.name)

# The entry test above observes the incoming ecx, but the context value held
# in esi at the actual call site is what turns up poisoned.  Guard there too
# and unwind through the function's real multi-pop epilogue.
call_anchor = '''    eax = esp + 0x2C; /* 0x0043687F: lea eax, [esp + 0x2c] */
    PUSH32(esp, eax); /* 0x00436883: push eax */
    ecx = esi; /* 0x00436884: mov ecx, esi */
    RECOMP_CALL(sub_0040575E); /* 0x00436886: call 0x40575e */'''
call_repl = '''    eax = esp + 0x2C; /* 0x0043687F: lea eax, [esp + 0x2c] */
    if ((void_vm_ctx_barrier(esi) & 0xFFFF0000u) == 0xDEAD0000u) { eax = 0; goto L_00436AB1; } /* host workaround: poisoned VM context at call site */
    PUSH32(esp, eax); /* 0x00436883: push eax */
    ecx = esi; /* 0x00436884: mov ecx, esi */
    RECOMP_CALL(sub_0040575E); /* 0x00436886: call 0x40575e */'''
plain = '''    if ((esi & 0xFFFF0000u) == 0xDEAD0000u) { eax = 0; goto L_00436AB1; } /* host workaround: poisoned VM context at call site */
'''
new_guard_line = call_repl.split('\n')[1]
old_guard = next((ln for ln in t.splitlines() if 'host workaround: poisoned VM context at call site' in ln), None)
if old_guard is None:
    if call_anchor not in t:
        raise SystemExit('call-site anchor not found in functions_0046.c')
    t = t.replace(call_anchor, call_repl, 1)
    print('call-site guard inserted', f.name)
elif old_guard != new_guard_line:
    t = t.replace(old_guard, new_guard_line, 1)
    print('call-site guard upgraded to external barrier', f.name)
proto = 'extern uint32_t void_vm_ctx_barrier(uint32_t v);\n'
if proto not in t:
    marker = '#include "functions.h"\n'
    if marker not in t:
        raise SystemExit('include anchor not found')
    t = t.replace(marker, marker + proto, 1)
    print('prototype added', f.name)

f.write_text(t, encoding='utf-8')
print('vm deadguard done')
