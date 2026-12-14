from pathlib import Path

p = Path(r'F:\DS2-Android-DSH\ext\android-win32-d3d9-host\host\network.c')
t = p.read_text(encoding='utf-8')

marker = '/* ------------------------------------------------- WSARecv/WSASend overlapped API (DS2 port) */'
if marker not in t:
    t += r'''

/* ------------------------------------------------- WSARecv/WSASend overlapped API (DS2 port) */
/* Dead Space 2's online layer (started from the main menu) uses the overlapped
 * Winsock entry points on a UDP socket. The port is offline: a receive that
 * would block is reported as pending (WSA_IO_PENDING) when the caller supplied
 * an OVERLAPPED structure, exactly as a Windows provider queues it; without
 * one it reports WSAEWOULDBLOCK. A completed immediate transfer fills the
 * byte count and the OVERLAPPED's InternalHigh. */
#define DS2_WSA_IO_PENDING 997u

static uint32_t ds2_wsabuf_first(uint32_t s, uint32_t buffers, uint32_t count, uint32_t *length)
{
    if (!count || count > 4096 || !buffers || !void_vm_readable(buffers, count * 8u)) {
        void_set_last_error(WSA_EINVAL);
        return 0;
    }
    (void)s;
    *length = MEM32(buffers);
    return MEM32(buffers + 4u);
}

WINAPI_EXPORT("ws2_32.dll", WSARecvFrom, 9)
{
    uint32_t s = ARG(0), buffers = ARG(1), count = ARG(2), received = ARG(3), flags = ARG(4);
    uint32_t from = ARG(5), fromlen = ARG(6), overlapped = ARG(7);
    uint32_t length = 0, buffer = ds2_wsabuf_first(s, buffers, count, &length);
    if (!count || count > 4096 || !buffers) return UINT32_MAX;
    uint32_t f = flags ? MEM32(flags) : 0;
    uint32_t r = do_recv(s, buffer, length, f & ~2u, from, fromlen);
    if (r == UINT32_MAX) {
        if (overlapped && void_get_last_error() == WSA_EWOULDBLOCK) void_set_last_error(DS2_WSA_IO_PENDING);
        return UINT32_MAX;
    }
    if (received) MEM32(received) = r;
    if (flags) MEM32(flags) = 0;
    if (overlapped) MEM32(overlapped + 12u) = r;
    void_set_last_error(0);
    return 0;
}

WINAPI_EXPORT("ws2_32.dll", WSARecv, 7)
{
    uint32_t s = ARG(0), buffers = ARG(1), count = ARG(2), received = ARG(3), flags = ARG(4), overlapped = ARG(5);
    uint32_t length = 0, buffer = ds2_wsabuf_first(s, buffers, count, &length);
    if (!count || count > 4096 || !buffers) return UINT32_MAX;
    uint32_t f = flags ? MEM32(flags) : 0;
    uint32_t r = do_recv(s, buffer, length, f & ~2u, 0, 0);
    if (r == UINT32_MAX) {
        if (overlapped && void_get_last_error() == WSA_EWOULDBLOCK) void_set_last_error(DS2_WSA_IO_PENDING);
        return UINT32_MAX;
    }
    if (received) MEM32(received) = r;
    if (flags) MEM32(flags) = 0;
    if (overlapped) MEM32(overlapped + 12u) = r;
    void_set_last_error(0);
    return 0;
}

WINAPI_EXPORT("ws2_32.dll", WSASend, 7)
{
    uint32_t s = ARG(0), buffers = ARG(1), count = ARG(2), sent = ARG(3), flags = ARG(4), overlapped = ARG(5);
    uint32_t length = 0, buffer = ds2_wsabuf_first(s, buffers, count, &length);
    if (!count || count > 4096 || !buffers) return UINT32_MAX;
    uint32_t r = do_send(s, buffer, length, flags ? MEM32(flags) : 0, 0, 0);
    if (r == UINT32_MAX) {
        if (overlapped && void_get_last_error() == WSA_EWOULDBLOCK) void_set_last_error(DS2_WSA_IO_PENDING);
        return UINT32_MAX;
    }
    if (sent) MEM32(sent) = r;
    if (overlapped) MEM32(overlapped + 12u) = r;
    void_set_last_error(0);
    return 0;
}

WINAPI_EXPORT("ws2_32.dll", WSASendTo, 9)
{
    uint32_t s = ARG(0), buffers = ARG(1), count = ARG(2), sent = ARG(3), flags = ARG(4);
    uint32_t to = ARG(5), tolen = ARG(6), overlapped = ARG(7);
    uint32_t length = 0, buffer = ds2_wsabuf_first(s, buffers, count, &length);
    if (!count || count > 4096 || !buffers) return UINT32_MAX;
    uint32_t r = do_send(s, buffer, length, flags ? MEM32(flags) : 0, to, tolen);
    if (r == UINT32_MAX) {
        if (overlapped && void_get_last_error() == WSA_EWOULDBLOCK) void_set_last_error(DS2_WSA_IO_PENDING);
        return UINT32_MAX;
    }
    if (sent) MEM32(sent) = r;
    if (overlapped) MEM32(overlapped + 12u) = r;
    void_set_last_error(0);
    return 0;
}

WINAPI_EXPORT("ws2_32.dll", WSAGetOverlappedResult, 5)
{
    uint32_t overlapped = ARG(1), transferred = ARG(2), wait = ARG(3), flags = ARG(4);
    (void)wait;
    if (!overlapped || !void_vm_readable(overlapped, 32)) { void_set_last_error(WSA_EFAULT); return 0; }
    uint32_t internal = MEM32(overlapped);
    /* The port never queues an operation it cannot complete: Internal == 0 is an
     * immediate completion (the transfer count was stored in InternalHigh). */
    if (internal != 0) { void_set_last_error(DS2_WSA_IO_PENDING); return 0; }
    if (transferred) MEM32(transferred) = MEM32(overlapped + 12u);
    if (flags) MEM32(flags) = 0;
    void_set_last_error(0);
    return 1;
}
'''
    p.write_text(t, encoding='utf-8')
    print('appended winsock overlapped shims')
else:
    print('already patched')
