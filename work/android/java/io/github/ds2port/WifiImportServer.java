package io.github.ds2port;

import android.util.Log;

import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.NetworkInterface;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.atomic.AtomicLong;

/**
 * Local HTTP endpoint used to import the original PC data over Wi-Fi.
 *
 * The PC browser opens http://<phone-ip>:<port>/<token>/, picks the game folder
 * and uploads it (webkitdirectory). Files are written only into this app's own
 * external data directory and only when the relative path is one of the data
 * names the reader understands (DS2DAT*.DAT or movies/en/*.vp6).
 */
public final class WifiImportServer {
    public interface Listener {
        void onState(String text);

        void onUploaded(String relative, long bytes);
    }

    private static final String TAG = "DS2PortWifi";

    private final File root;
    private final int requestedPort;
    private final long maxBytes;
    private final Listener listener;
    private final String token;
    private final AtomicLong receivedBytes = new AtomicLong();
    private final AtomicLong fileCount = new AtomicLong();
    private volatile boolean running;
    private ServerSocket serverSocket;
    private Thread acceptThread;
    private int boundPort;

    public WifiImportServer(File root, int port, long maxBytes, Listener listener) {
        this.root = root;
        this.requestedPort = port;
        this.maxBytes = maxBytes;
        this.listener = listener;
        byte[] random = new byte[6];
        new SecureRandom().nextBytes(random);
        StringBuilder sb = new StringBuilder();
        for (byte b : random) sb.append(String.format(Locale.ROOT, "%02x", b));
        this.token = sb.toString();
    }

    public void start() throws IOException {
        IOException last = null;
        for (int port = requestedPort; port < requestedPort + 12; port++) {
            try {
                serverSocket = new ServerSocket();
                serverSocket.setReuseAddress(true);
                serverSocket.bind(new InetSocketAddress(port));
                boundPort = port;
                break;
            } catch (IOException e) {
                last = e;
                if (serverSocket != null) {
                    try {
                        serverSocket.close();
                    } catch (IOException ignored) {
                    }
                }
            }
        }
        if (serverSocket == null) {
            throw last == null ? new IOException("no free port") : last;
        }
        running = true;
        acceptThread = new Thread(new Runnable() {
            @Override
            public void run() {
                acceptLoop();
            }
        }, "ds2-wifi-accept");
        acceptThread.setDaemon(true);
        acceptThread.start();
        listener.onState("Wi-Fi 导入服务已启动：" + url());
        Log.i(TAG, "listening on port " + boundPort);
    }

    public void stop() {
        running = false;
        if (serverSocket != null) {
            try {
                serverSocket.close();
            } catch (IOException ignored) {
            }
            serverSocket = null;
        }
    }

    public String url() {
        return "http://" + localIpv4() + ":" + boundPort + "/" + token + "/";
    }

    private String localIpv4() {
        String fallback = null;
        try {
            for (NetworkInterface nic : Collections.list(NetworkInterface.getNetworkInterfaces())) {
                if (!nic.isUp() || nic.isLoopback()) continue;
                for (InetAddress address : Collections.list(nic.getInetAddresses())) {
                    if (!(address instanceof Inet4Address)) continue;
                    String host = address.getHostAddress();
                    if (host == null || host.startsWith("127.")) continue;
                    if (nic.getName().startsWith("wlan")) return host;
                    if (fallback == null) fallback = host;
                }
            }
        } catch (Exception e) {
            Log.w(TAG, "interface scan failed", e);
        }
        return fallback == null ? "127.0.0.1" : fallback;
    }

    private void acceptLoop() {
        while (running) {
            Socket socket;
            try {
                socket = serverSocket.accept();
            } catch (IOException e) {
                if (running) Log.w(TAG, "accept failed", e);
                continue;
            }
            try {
                handle(socket);
            } catch (Throwable t) {
                Log.w(TAG, "request failed", t);
            } finally {
                try {
                    socket.close();
                } catch (IOException ignored) {
                }
            }
        }
    }

    private void handle(Socket socket) throws IOException {
        socket.setSoTimeout(120000);
        InputStream raw = new BufferedInputStream(socket.getInputStream(), 1 << 16);
        OutputStream out = new BufferedOutputStream(socket.getOutputStream(), 1 << 14);

        String requestLine = readLine(raw);
        if (requestLine == null) return;
        String[] parts = requestLine.split(" ");
        if (parts.length < 2) {
            respond(out, 400, "bad request");
            return;
        }
        String method = parts[0];
        String target = parts[1];

        long contentLength = -1;
        String header;
        while ((header = readLine(raw)) != null && header.length() > 0) {
            int colon = header.indexOf(':');
            if (colon <= 0) continue;
            String name = header.substring(0, colon).trim().toLowerCase(Locale.ROOT);
            String value = header.substring(colon + 1).trim();
            if (name.equals("content-length")) {
                try {
                    contentLength = Long.parseLong(value);
                } catch (NumberFormatException ignored) {
                }
            }
        }

        String path = target;
        int query = path.indexOf('?');
        String queryString = "";
        if (query >= 0) {
            queryString = path.substring(query + 1);
            path = path.substring(0, query);
        }

        if (!path.startsWith("/" + token)) {
            respond(out, 403, "forbidden: open the URL shown in the app");
            return;
        }
        String rest = path.substring(("/" + token).length());

        if (method.equals("GET") && (rest.equals("/") || rest.isEmpty())) {
            byte[] page = html().getBytes(StandardCharsets.UTF_8);
            writeHeaders(out, 200, "text/html; charset=utf-8", page.length);
            out.write(page);
            out.flush();
            return;
        }
        if (method.equals("GET") && rest.equals("/status")) {
            String body = "files=" + fileCount.get() + "\nbytes=" + receivedBytes.get() + "\n";
            byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
            writeHeaders(out, 200, "text/plain; charset=utf-8", bytes.length);
            out.write(bytes);
            out.flush();
            return;
        }
        if (method.equals("PUT") || method.equals("POST")) {
            if (!rest.equals("/upload")) {
                respond(out, 404, "not found");
                return;
            }
            if (contentLength < 0) {
                respond(out, 411, "length required");
                return;
            }
            if (contentLength == 0) {
                respond(out, 400, "empty body");
                return;
            }
            if (receivedBytes.get() + contentLength > maxBytes) {
                respond(out, 413, "too large");
                return;
            }
            String relative = null;
            for (String pair : queryString.split("&")) {
                int eq = pair.indexOf('=');
                if (eq <= 0) continue;
                if (pair.substring(0, eq).equals("path")) {
                    relative = URLDecoder.decode(pair.substring(eq + 1), "UTF-8");
                }
            }
            String safe = normalize(relative);
            if (safe == null) {
                respond(out, 400, "unsupported path: " + relative);
                return;
            }
            File targetFile = new File(root, safe);
            File parent = targetFile.getParentFile();
            if (parent != null && !parent.isDirectory() && !parent.mkdirs()) {
                respond(out, 500, "cannot create directory");
                return;
            }
            long written = copyBody(raw, targetFile, contentLength);
            if (written != contentLength) {
                respond(out, 500, "short write");
                return;
            }
            receivedBytes.addAndGet(written);
            fileCount.incrementAndGet();
            listener.onUploaded(safe, written);
            respond(out, 200, "ok");
            return;
        }
        respond(out, 405, "method not allowed");
    }

    private static String normalize(String rawPath) {
        if (rawPath == null) return null;
        String path = rawPath.replace('\\', '/');
        while (path.startsWith("/")) path = path.substring(1);
        if (path.length() == 0 || path.contains("..") || path.contains(":")) return null;
        for (int i = 0; i < 3 && !allowed(path) && path.contains("/"); i++) {
            path = path.substring(path.indexOf('/') + 1);
        }
        return allowed(path) ? path : null;
    }

    private static boolean allowed(String path) {
        if (path.matches("(?i)DS2DAT[0-9]+\\.DAT")) return true;
        return path.matches("(?i)movies/en/[^/]+\\.vp6");
    }

    private static long copyBody(InputStream in, File target, long length)
            throws IOException {
        FileOutputStream out = null;
        long done = 0;
        try {
            out = new FileOutputStream(target);
            byte[] buffer = new byte[1 << 20];
            while (done < length) {
                int want = (int) Math.min(buffer.length, length - done);
                int read = in.read(buffer, 0, want);
                if (read <= 0) break;
                out.write(buffer, 0, read);
                done += read;
            }
            out.flush();
        } finally {
            if (out != null) out.close();
        }
        return done;
    }

    private String html() {
        return "<!doctype html><meta charset=\"utf-8\"><title>DS2 数据导入</title>"
                + "<style>body{font-family:sans-serif;max-width:900px;margin:2em auto;padding:0 1em}"
                + "pre{background:#111;color:#9fc;padding:1em;white-space:pre-wrap}</style>"
                + "<h2>死亡空间 2 · 安卓候选 · Wi-Fi 导入</h2>"
                + "<p>在 PC 上选择包含 <code>DS2DAT*.DAT</code> 与 <code>movies/en</code> 的游戏文件夹，"
                + "点“上传”。文件只写入手机本应用目录，不覆盖你的原数据。</p>"
                + "<input id=\"f\" type=\"file\" webkitdirectory multiple>"
                + "<button id=\"b\" onclick=\"go()\">上传</button>"
                + "<pre id=\"l\">等待选择文件夹…</pre>"
                + "<script>"
                + "const l=document.getElementById('l'),f=document.getElementById('f'),b=document.getElementById('b');"
                + "async function go(){const fs=[...f.files];if(!fs.length){l.textContent='请先选择文件夹';return;}"
                + "b.disabled=true;let ok=0,bad=0;"
                + "for(const x of fs){l.textContent='上传中 '+(ok+bad)+'/'+fs.length+'  '+x.webkitRelativePath;"
                + "try{const r=await fetch('upload?path='+encodeURIComponent(x.webkitRelativePath),{method:'PUT',body:x});"
                + "if(r.ok){ok++}else{bad++;l.textContent+='\\n失败 '+r.status+' '+x.webkitRelativePath;}}"
                + "catch(e){bad++;l.textContent+='\\n错误 '+e;}}"
                + "b.disabled=false;l.textContent='完成：成功 '+ok+' 个，失败 '+bad+' 个。\\n回到手机点“开始校验”。';}"
                + "</script>";
    }

    private static String readLine(InputStream in) throws IOException {
        StringBuilder sb = new StringBuilder();
        int c;
        while ((c = in.read()) >= 0) {
            if (c == '\n') return sb.toString();
            if (c != '\r') sb.append((char) c);
            if (sb.length() > 8192) return null;
        }
        return sb.length() == 0 ? null : sb.toString();
    }

    private static void writeHeaders(OutputStream out, int code, String type, long length)
            throws IOException {
        String reason = code == 200 ? "OK" : (code == 400 ? "Bad Request"
                : code == 403 ? "Forbidden" : code == 404 ? "Not Found"
                : code == 405 ? "Method Not Allowed" : code == 413 ? "Payload Too Large"
                : code == 411 ? "Length Required" : "Error");
        String headers = "HTTP/1.1 " + code + " " + reason + "\r\n"
                + "Content-Type: " + type + "\r\n"
                + "Content-Length: " + length + "\r\n"
                + "Cache-Control: no-store\r\n"
                + "Connection: close\r\n\r\n";
        out.write(headers.getBytes(StandardCharsets.US_ASCII));
    }

    private static void respond(OutputStream out, int code, String body) throws IOException {
        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        writeHeaders(out, code, "text/plain; charset=utf-8", bytes.length);
        out.write(bytes);
        out.flush();
    }
}
