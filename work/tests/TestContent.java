package io.github.ds2port;

import java.io.*;
import java.lang.reflect.*;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;

/** Run the real HTTP request handler over in-memory sockets. Never bind a port or touch a device. */
public class TestContent {
    static final String INI = "\ufeff[Fixes]\nFixInputHistory=1\n[General]\r\nSkipIntro=1 ; test\n[Graphics]\nMaxAnisotropy=8\n"
            + "[Input]\nInvertABXYButtons=1\n[Modding]\nLoadASIPlugins=1\n";
    static final byte[] INI_BYTES = INI.getBytes(StandardCharsets.UTF_8);
    static class Client extends Socket {
        final ByteArrayInputStream in;
        final ByteArrayOutputStream out = new ByteArrayOutputStream();
        Client(byte[] request) { in = new ByteArrayInputStream(request); }
        @Override public void setSoTimeout(int i) {}
        @Override public InputStream getInputStream() { return in; }
        @Override public OutputStream getOutputStream() { return out; }
    }
    static class Upload {
        final WifiImportServer server;
        final String token;
        String result;
        Upload(File dest, File base) throws Exception {
            server = new WifiImportServer(dest,base,8088,14L<<30,new WifiImportServer.Listener(){
                public void onState(String text){}
                public void onComplete(String summary){result = summary;}
                public void onUploaded(String relative,long bytes){}
            });
            Field field = WifiImportServer.class.getDeclaredField("running");
            field.setAccessible(true);
            field.setBoolean(server,true);
            field = WifiImportServer.class.getDeclaredField("token");
            field.setAccessible(true);
            token = (String)field.get(server);
        }
        String send(String verb, String path, byte[] body, int expected, int padding) throws Exception {
            String headers = verb+" /"+token+"/"+path+" HTTP/1.1\r\nContent-Length: "
                    +(body.length+padding)+"\r\n\r\n";
            ByteArrayOutputStream all = new ByteArrayOutputStream();
            all.write(headers.getBytes(StandardCharsets.UTF_8));
            all.write(body);
            Client socket = new Client(all.toByteArray());
            Method handle = WifiImportServer.class.getDeclaredMethod("handle",Socket.class);
            handle.setAccessible(true);
            handle.invoke(server,socket);
            String response = socket.out.toString("UTF-8");
            if(!response.startsWith("HTTP/1.1 "+expected+" ")) throw new AssertionError(response);
            return response.substring(response.indexOf("\r\n\r\n")+4);
        }
        void post(String path, int expected) throws Exception { send("POST",path,new byte[0],expected,0); }
        void file(String path, byte[] bytes, int expected) throws Exception { send("PUT","upload?path="+path,bytes,expected,0); }
    }
    static byte[] smallBigh() {
        return java.nio.ByteBuffer.allocate(40).putInt(0x42494748).putInt(Integer.reverseBytes(40))
                .putInt(1).putInt(36).putInt(36).putInt(4).putInt(1234).array();
    }
    public static void main(String[] args) throws Exception {
        Path scratch = Files.createTempDirectory(Paths.get(args[0]), "test-");
        File base = new File(args[1]), dest = scratch.resolve("Addons").toFile();
        Upload extra = new Upload(dest,base);
        String page=extra.send("GET","",new byte[0],200,0);
        Files.writeString(Paths.get(args[0],"patch-client.js"),page.split("<script>")[1].split("</script>")[0]);
        extra.post("begin",200);
        extra.file("mArKeRpAtCh.iNi", INI_BYTES,200);
        extra.post("commit",200);
        ContentPacks ini=ContentPacks.inspect(base,dest);
        assert ini.anisotropy==8 && ini.invertABXY && ini.skipIntro && ini.fixInputHistory && !ini.severed;
        assert extra.result.contains("Marker Patch");
        for(String path:new String[]{"test.exe","dinput8.dll","SeveredPC.asi","DS2DAT4.DAT","../env.txt",
                                     "DS2DAT1.DAT","movies/en/foo.vp6","junk/DS2DAT2.DAT"}){
            extra.post("begin",200);
            extra.file(path,INI_BYTES,400);
            extra.post("commit",400);
        }
        extra.post("begin",200);
        extra.send("PUT","upload?path=DS2DAT2.DAT",smallBigh(),400,21);
        extra.post("commit",400);
        extra.post("begin",200);
        extra.file("DS2DAT2.DAT",smallBigh(),200);
        extra.post("commit",400);
        extra.post("begin",200);
        byte[] bad = smallBigh();
        bad[19]=39;
        extra.file("DS2DAT0.DAT",bad,200);
        extra.post("commit",400);
        extra.post("begin",200);
        extra.file("MarkerPatch.ini",new byte[65537],400);
        assert Arrays.equals(Files.readAllBytes(dest.toPath().resolve("MarkerPatch.ini")), INI_BYTES);
        assert dest.list().length==1;
        extra.post("begin",200);
        extra.file("DS2DAT3.DAT",smallBigh(),200);
        extra.post("commit",200);
        assert ContentPacks.inspect(base,dest).icons && !ContentPacks.inspect(base,dest).marker;
        assert scratch.toFile().listFiles((d,n)->n.startsWith("Addons.previous-")).length==1;
        System.out.println("PASS partial import, Marker settings, disallowed files, truncation, wrong episode, bad bounds, INI limit, rollback, clean replacement");
        File location=scratch.resolve("DS2").toFile();
        Upload full = new Upload(location,null);
        page=full.send("GET","",new byte[0],200,0);
        Files.writeString(Paths.get(args[0],"full-client.js"),page.split("<script>")[1].split("</script>")[0]);
        full.post("begin",200);
        full.file("DS2DAT0.DAT",smallBigh(),200);
        full.post("commit",400);
        assert !location.exists();
        full.post("begin",200);
        for(String s:ContentPacks.BASE) full.file(s.toLowerCase(Locale.ROOT),smallBigh(),200);
        full.file("Movies/EN/VT_01_01.VP6",new byte[]{1,2},200);
        full.file("MarkerPatch.ini",INI_BYTES,200);
        full.post("commit",200);
        assert ContentPacks.complete(location) && ContentPacks.inspect(location,null).marker;
        assert scratch.toFile().listFiles((d,n)->n.startsWith(".ds2-import-")).length==0;
        System.out.println("PASS full import, incomplete base rejected, filenames canonicalized, staging cleaned, no sockets bound");
    }
}
