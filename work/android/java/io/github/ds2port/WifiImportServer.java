package io.github.ds2port;

import android.util.Log;

import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.File;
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
        void onComplete(String summary);
    }

    private static final String TAG = "DS2PortWifi";

    private final File root, base;
    private DataImport batch;
    private volatile Socket active;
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

    public WifiImportServer(File root, File base, int port, long maxBytes, Listener listener) {
        this.base = base;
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
        Socket client = active;
        if (client != null) try { client.close(); } catch (IOException ignored) {}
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
        ServerSocket server = serverSocket;
        while (running) {
            Socket socket;
            try {
                socket = server.accept();
            } catch (IOException e) {
                if (running) Log.w(TAG, "accept failed", e);
                continue;
            }
            try {
                active = socket;
                if (running) handle(socket);
            } catch (Throwable t) {
                Log.w(TAG, "request failed", t);
            } finally {
                active = null;
                try {
                    socket.close();
                } catch (IOException ignored) {
                }
            }
        }
        discard();
    }

    private void discard() {
        if (batch != null) batch.close();
        batch = null;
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
        if (method.equals("POST") && (rest.equals("/begin") || rest.equals("/abort"))) {
            discard();
            if (rest.equals("/begin")) {
                batch = new DataImport(root, base);
                receivedBytes.set(0);
                fileCount.set(0);
            }
            respond(out, 200, "ok");
            return;
        }
        if (method.equals("POST") && rest.equals("/commit")) {
            if (batch == null || !running) { respond(out, 400, "尚未开始导入"); return; }
            try {
                String summary = batch.publish();
                listener.onComplete(summary);
                respond(out, 200, summary);
            } catch (IOException e) {
                respond(out, 400, String.valueOf(e.getMessage()));
            } finally {
                discard();
            }
            return;
        }
        if (method.equals("PUT") && rest.equals("/upload")) {
            if (batch == null) { respond(out, 400, "请重新开始导入"); return; }
            if (contentLength <= 0 || contentLength > maxBytes - receivedBytes.get()) {
                discard();
                respond(out, 413, "文件大小无效或超出限制");
                return;
            }
            String safe = queryString.startsWith("path=")
                    ? ContentPacks.canonical(URLDecoder.decode(queryString.substring(5), "UTF-8"), base != null)
                    : null;
            if (safe == null) { discard(); respond(out, 400, "不支持此文件"); return; }
            try {
                long written = batch.copy(safe, raw, contentLength);
                receivedBytes.addAndGet(written);
                fileCount.incrementAndGet();
                listener.onUploaded(safe, written);
                respond(out, 200, "ok");
            } catch (IOException e) {
                discard();
                respond(out, 400, String.valueOf(e.getMessage()));
            }
            return;
        }
        respond(out, 405, "method not allowed");
    }

    private String html() {
        return "<!doctype html><meta charset=\"utf-8\"><title>DS2 数据导入</title>"
                + "<style>body{font-family:sans-serif;max-width:900px;margin:2em auto;padding:0 1em}"
                + "pre{background:#111;color:#9fc;padding:1em;white-space:pre-wrap}</style>"
                + "<h2>死亡空间 2 · 安卓候选 · Wi-Fi 导入</h2>"
                + (base == null
                    ? "<p>完整导入 · 选择含本体数据和 movies/en 的游戏目录。支持已装 Severed 和 Marker Patch 的游戏目录。</p>"
                    : "<p>仅补丁 · 选择已装补丁的游戏目录。只传 0、2、3 号包和 MarkerPatch.ini，沿用手机上的本体和影片。</p>")
                + "<p>自动跳过 EXE、DLL 和 ASI。校验成功后启用，旧目录会保留为备份。</p>"
                + "<input id=\"f\" type=\"file\" webkitdirectory multiple>"
                + "<button id=\"b\" onclick=\"go()\">上传</button>"
                + "<pre id=\"l\">等待选择文件夹…</pre>"
                + "<script>"
                + "const l=document.getElementById('l'),f=document.getElementById('f'),b=document.getElementById('b');"
                + "const allowed=" + (base == null
                    ? "/^(?:DS2DAT[01236789]\\.DAT|MarkerPatch\\.ini|movies\\/en\\/[a-z0-9_. -]+\\.vp6)$/i;"
                    : "/^(?:DS2DAT[023]\\.DAT|MarkerPatch\\.ini)$/i;")
                + "const name=x=>x.webkitRelativePath.split('/').slice(1).join('/');"
                + "async function req(url,body){const r=await fetch(url,{method:body?'PUT':'POST',body});"
                + "const msg=await r.text();if(!r.ok)throw Error(msg);return msg;}"
                + "async function go(){const fs=[...f.files].filter(x=>allowed.test(name(x)));"
                + "if(!fs.length){l.textContent='所选文件夹没有可导入的数据';return;}b.disabled=true;let ok=0;"
                + "try{await req('begin');for(const x of fs){l.textContent='上传中 '+(++ok)+'/'+fs.length+'  '+name(x);"
                + "await req('upload?path='+encodeURIComponent(name(x)),x);}"
                + "l.textContent='导入完成，回到手机停止 Wi-Fi 导入。\\n'+await req('commit');}"
                + "catch(e){l.textContent='导入中断 '+e;try{await req('abort')}catch(ignore){}}finally{b.disabled=false;}}"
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
