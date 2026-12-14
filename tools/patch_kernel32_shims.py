from pathlib import Path

root = Path(r'F:\DS2-Android-DSH\ext\android-win32-d3d9-host\host')

t = (root / 'threads.c').read_text(encoding='utf-8')
anchor = 'WINAPI_EXPORT(K32, GetCurrentProcessId, 0) { return 0x100u; }'
add = anchor + '''

/* The port is one normal-priority process; guest priority changes are accepted and ignored. */
WINAPI_EXPORT(K32, GetPriorityClass, 1) { (void)ARG(0); return 0x20u; }
WINAPI_EXPORT(K32, SetPriorityClass, 2) { (void)ARG(0); (void)ARG(1); return 1; }
/* APCs are never delivered: the guest thread functions are lifted, not native. */
WINAPI_EXPORT(K32, QueueUserAPC, 3) { (void)ARG(0); (void)ARG(1); (void)ARG(2); return 1; }'''
assert anchor in t
t = t.replace(anchor, add, 1)
(root / 'threads.c').write_text(t, encoding='utf-8')

k = (root / 'kernel32.c').read_text(encoding='utf-8')
k += '''

/* ----------------------------------------------------------------- volume */
/* The guest sees one drive; volume queries report it. */
WINAPI_EXPORT(K32, GetVolumePathNameW, 3)
{
    (void)ARG(0);
    uint32_t buffer = ARG(1), length = ARG(2);
    if (!buffer || length < 4) return 0;
    MEM16(buffer + 0) = 'C';
    MEM16(buffer + 2) = ':';
    MEM16(buffer + 4) = '\\\\';
    MEM16(buffer + 6) = 0;
    return 1;
}
'''
(root / 'kernel32.c').write_text(k, encoding='utf-8')
print('added kernel32 shims')
