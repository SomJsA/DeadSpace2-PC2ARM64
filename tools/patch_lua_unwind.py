"""Restore the native continuation around the DS2 protected Lua call after lifting."""
from pathlib import Path
import re
import sys

root = Path(__file__).resolve().parents[1]
generated = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "generated"
paths = [f for f in (generated / "deadspace2").glob("functions_*.c")
         if f.name == "functions_0629.c"]
if len(paths) != 1:
    raise SystemExit("review protected call unit after lift")
path = paths[0]
source = path.read_text(encoding="utf8")
header = r"""
/* DS2 Lua has a single guest _setjmp3/longjmp pair. The x86 CRT already
 * restores nonvolatile guest registers and ESP, but its jump to RECOMP_RETADDR
 * unwinds only the lifted CRT function. Pair it with the C continuation on
 * the current native stack. Never unwind to a different guest or thread. */
struct ds2_lua_scope {
    struct ds2_lua_scope *prev;
    uint32_t buf;
    jmp_buf resume;
};
static __thread struct ds2_lua_scope *ds2_lua_top;
extern void void_log(const char *, ...);
extern int void_vm_readable(uint32_t, uint32_t);
extern _Noreturn void void_fatal(const char *, ...);

static void ds2_lua_report(uint32_t buf) {
    static __thread unsigned count;
    if (++count > 12) return;
    uint32_t state = MEM32(buf + 0x4c);
    uint32_t top = MEM32(state + 8);
    const char *msg = "";
    if (top >= 8 && void_vm_readable(top - 8, 8) && MEM32(top - 8) == 4) {
        uint32_t str = MEM32(top - 4);
        if (str && str < 0x7fffff00 && void_vm_readable(str, 192))
            msg = (const char *)GPTR(str + 16);
    }
    void_log("[ds2-lua] protected return #%u status=%u state=%08x %.160s", count,
             MEM32(buf + 0x40), state, msg);
}
"""
saved = "    RECOMP_CALL(sub_0143B5B4); /* 0x013ED523: call 0x143b5b4 */"
icall = "    RECOMP_ICALL(MEM32(ebp + 0xC)); /* 0x013ED537: call dword ptr [ebp + 0xc] */"
jump = "    RECOMP_CALL(sub_0143B500); /* 0x013ED4DB: call 0x143b500 */"
edits = [
    ('#include "functions.h"', '#include <setjmp.h>\n#include "functions.h"\n'+header),
    (saved, saved + r"""
    struct ds2_lua_scope scope = { .prev = ds2_lua_top, .buf = ebp - 0x44u };
    ds2_lua_top = &scope;
    if (setjmp(scope.resume)) {
        ds2_lua_top = scope.prev;
        RECOMP_REGS_IN();
        ds2_lua_report(scope.buf);
    }"""),
    (icall, icall + "\n    ds2_lua_top = scope.prev;"),
    (jump, jump + r"""
    if (!ds2_lua_top || ds2_lua_top->buf != edx || !eax ||
        MEM32(edx) != ebp || MEM32(edx + 16) + 4 != esp ||
        MEM32(edx + 20) != RECOMP_RETADDR)
        void_fatal("unmatched DS2 Lua continuation buf=%08x fp=%08x sp=%08x", edx, ebp, esp);
    RECOMP_REGS_OUT();
    longjmp(ds2_lua_top->resume, 1);"""),
]
if 'struct ds2_lua_scope' in source:
    if not all(new in source for _, new in edits):
        raise SystemExit("stale Lua continuation patch: relift this unit first")
    print("Lua continuation matches")
else:
    for old, new in edits:
        if source.count(old) != 1:
            raise SystemExit("changed lift, review "+old)
        source = source.replace(old,new)
    path.write_bytes(source.encode())
    print("Lua continuation installed at 013ED523 / 013ED4DB")
