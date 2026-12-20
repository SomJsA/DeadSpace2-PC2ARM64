"""Lower two known unsupported CLFLUSH instructions in the DS2 ARM64 AOT build."""


SITES = {"00853E70": "2086d00", "00853E77": "2086f00"}


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Expected exactly one occurrence of {old!r}")
    return text.replace(old, new)


def patch_generated(text):
    include = '#include "functions.h"'
    text = replace_once(text, include, include + '\nextern void void_log(const char *format, ...);')
    for address, operand in SITES.items():
        trap = f'    void_lift_trap(0x{address}u, "clflush byte ptr [eax + 0x{operand}]");'
        replacement = f'''    {{
        /* The guest flush of coherent host memory needs no ARM operation. */
        static uint64_t hits_{address};
        uint64_t hit = __atomic_fetch_add(&hits_{address}, 1u, __ATOMIC_RELAXED);
        if (hit < 4u) void_log("[clflush] no-op site={address}");
    }}'''
        text = replace_once(text, trap, replacement)
    return text


def verify_fixed(data):
    for address, operand in SITES.items():
        if f"clflush byte ptr [eax + 0x{operand}]".encode() in data:
            raise ValueError(f"Original CLFLUSH trap still present at {address}")
        if data.count(f"[clflush] no-op site={address}".encode()) != 1:
            raise ValueError(f"Missing or duplicate CLFLUSH marker for {address}")
