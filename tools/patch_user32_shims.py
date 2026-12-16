from pathlib import Path

p = Path(__file__).resolve().parents[1] / 'ext/android-win32-d3d9-host/host/user32.c'
t = p.read_text(encoding='utf-8')

batch = '''

/* --------------------------------------------------- single instance etc. */
/* The port is one guest process: no other window exists to find, the keyboard
 * is the virtual one and notifications are not delivered. */
WINAPI_EXPORT(U32, FindWindowW, 2) { (void)ARG(0); (void)ARG(1); return 0; }
WINAPI_EXPORT(U32, FindWindowA, 2) { (void)ARG(0); (void)ARG(1); return 0; }
/* x86 stdcall: lParam, lpString, cchSize. Never pop the saved ESI slot. */
WINAPI_EXPORT(U32, GetKeyNameTextW, 3) { (void)ARG(0); (void)ARG(1); (void)ARG(2); return 0; }
WINAPI_EXPORT(U32, GetKeyNameTextA, 3) { (void)ARG(0); (void)ARG(1); (void)ARG(2); return 0; }
WINAPI_EXPORT(U32, MapVirtualKeyExA, 3) { (void)ARG(0); (void)ARG(1); (void)ARG(2); return 0; }
WINAPI_EXPORT(U32, MapVirtualKeyExW, 3) { (void)ARG(0); (void)ARG(1); (void)ARG(2); return 0; }
WINAPI_EXPORT(U32, GetKeyboardLayout, 1) { (void)ARG(0); return 0x04090409u; }
WINAPI_EXPORT(U32, GetKeyboardLayoutNameA, 1)
{
    uint32_t out = ARG(0);
    if (out) { MEM8(out + 0) = '0'; MEM8(out + 1) = '0'; MEM8(out + 2) = '0'; MEM8(out + 3) = '0';
               MEM8(out + 4) = '0'; MEM8(out + 5) = '4'; MEM8(out + 6) = '0'; MEM8(out + 7) = '9';
               MEM8(out + 8) = 0; }
    return 1;
}
WINAPI_EXPORT(U32, IntersectRect, 3)
{
    uint32_t dst = ARG(0), a = ARG(1), b = ARG(2);
    int32_t al = (int32_t)MEM32(a), at = (int32_t)MEM32(a + 4), ar = (int32_t)MEM32(a + 8), ab = (int32_t)MEM32(a + 12);
    int32_t bl = (int32_t)MEM32(b), bt = (int32_t)MEM32(b + 4), br = (int32_t)MEM32(b + 8), bb = (int32_t)MEM32(b + 12);
    int32_t l = al > bl ? al : bl, tp = at > bt ? at : bt;
    int32_t r = ar < br ? ar : br, bo = ab < bb ? ab : bb;
    if (l >= r || tp >= bo) { MEM32(dst) = 0; MEM32(dst + 4) = 0; MEM32(dst + 8) = 0; MEM32(dst + 12) = 0; return 0; }
    MEM32(dst) = (uint32_t)l; MEM32(dst + 4) = (uint32_t)tp;
    MEM32(dst + 8) = (uint32_t)r; MEM32(dst + 12) = (uint32_t)bo;
    return 1;
}
WINAPI_EXPORT(U32, RegisterDeviceNotificationA, 3) { (void)ARG(0); (void)ARG(1); (void)ARG(2); return 0; }
WINAPI_EXPORT(U32, RegisterDeviceNotificationW, 3) { (void)ARG(0); (void)ARG(1); (void)ARG(2); return 0; }
WINAPI_EXPORT(U32, UnregisterDeviceNotification, 1) { (void)ARG(0); return 1; }
WINAPI_EXPORT("imm32.dll", ImmDisableIME, 1) { (void)ARG(0); return 1; }
'''

if 'WINAPI_EXPORT(U32, GetKeyNameTextW,' in t:
    if batch.strip() not in t:
        raise SystemExit('existing shims differ, review instead of appending duplicates')
    raise SystemExit(0)
p.write_text(t + batch, encoding='utf-8')
print('added user32 batch shims')
