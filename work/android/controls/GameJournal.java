package io.github.ds2port;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.StandardCopyOption;
import java.util.Arrays;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

/** Bounded local history of the two host files that are truncated by void_log_open. */
final class GameJournal {
    static final int MIB = 1024 * 1024;
    private static final int CRASH = 8192, META = 4096;
    private static final byte[] OMIT = "\n[report] ... middle omitted ...\n".getBytes(StandardCharsets.UTF_8);
    private final File data, history;
    GameJournal(File data, File privateDir) {
        this.data = data;
        this.history = new File(privateDir, "ds2-exits");
    }
    private static boolean regular(File f) {
        return f != null && Files.isRegularFile(f.toPath(), LinkOption.NOFOLLOW_LINKS);
    }
    private static byte[] read(File file, int limit) throws IOException {
        if (!regular(file)) return new byte[0];
        try (RandomAccessFile in = new RandomAccessFile(file,"r")) {
            long size = in.length();
            byte[] buf = new byte[(int)Math.min(size,limit)];
            if (size <= limit) in.readFully(buf);
            else {
                int head = Math.min(64*1024,limit/4);
                in.readFully(buf,0,head);
                int tail = limit-head-OMIT.length;
                System.arraycopy(OMIT,0,buf,head,OMIT.length);
                in.seek(size-tail);
                in.readFully(buf,head+OMIT.length,tail);
            }
            return buf;
        }
    }
    static final class Run {
        final long stamp, start;
        final int pid;
        String prefix="", title="";
        private static long number(String info,String key) {
            java.util.regex.Matcher m=java.util.regex.Pattern.compile("(?:^|\\s)"+key+"=(\\d{1,16})\\b").matcher(info);
            return m.find()?Long.parseLong(m.group(1)):0;
        }
        final String info;
        final byte[] crash, log;
        Run(String info, byte[] crash, byte[] log) {
            this.info=info; this.crash=crash; this.log=log;
            start=number(info,"startMs");
            stamp=Math.max(number(info,"logModifiedMs"),number(info,"crashModifiedMs"));
            pid=(int)number(info,"pid");
        }
        boolean hasEvidence() {return crash.length>0 || log.length>0;}
        boolean fault() {
            String stop = new String(crash,StandardCharsets.UTF_8).trim();
            if (!stop.isEmpty() && !"Clean exit".equals(stop)) return true;
            int size=Math.min(32768,log.length);
            return new String(log,log.length-size,size,StandardCharsets.UTF_8).contains("[void] FATAL:");
        }
        boolean same(Run other) {
            return other!=null && info.equals(other.info) && Arrays.equals(crash,other.crash);
        }
        void put(ZipOutputStream zip,String prefix) throws IOException {
            entry(zip,prefix+"run.txt",info);
            entry(zip,prefix+"ds2-crash.txt",filter(crash));
            entry(zip,prefix+"ds2.log",filter(log));
            entry(zip,prefix+"clflush-counters.txt",counters(log));
        }
    }
    private static String counters(byte[] raw) {
        String text=new String(raw,StandardCharsets.UTF_8);
        int a=count(text,"site=00853E70"), b=count(text,"site=00853E77");
        return "clflush site=00853E70 count="+a+"\n"+
                "clflush site=00853E77 count="+b+"\n"+
                "source=filtered ds2.log; zero means no matching diagnostic marker was captured\n";
    }
    private static int count(String text,String needle) {
        int n=0,pos=0;
        while((pos=text.indexOf(needle,pos))>=0){n++;pos+=needle.length();}
        return n;
    }
    private static byte[] part(DataInputStream in,int max) throws IOException {
        int n=in.readInt();
        if(n<0 || n>max) throw new IOException("Bad record size");
        byte[] a=new byte[n];in.readFully(a);return a;
    }
    private static void part(DataOutputStream out,byte[] a) throws IOException {
        out.writeInt(a.length);out.write(a);
    }
    private void archive(String key,Run run) throws IOException {
        File dest=new File(history,key), temp=new File(history,key+".new");
        try(DataOutputStream out=new DataOutputStream(new BufferedOutputStream(new FileOutputStream(temp)))) {
            out.writeUTF(run.info);
            part(out,run.crash);part(out,run.log);
        }
        Files.move(temp.toPath(),dest.toPath(),StandardCopyOption.ATOMIC_MOVE,StandardCopyOption.REPLACE_EXISTING);
    }
    private Run load(String key) {
        File file=new File(history,key);
        if(!regular(file)) return null;
        try(DataInputStream stream=new DataInputStream(new BufferedInputStream(new FileInputStream(file)))) {
            return new Run(stream.readUTF(),part(stream,CRASH),part(stream,MIB));
        } catch(IOException ignored) {return null;}
    }
    private File locate(String name) {
        File[] roots={data, history.getParentFile(), data==null?null:data.getParentFile()};
        for(File root:roots) if(root!=null) {
            File candidate=new File(root,name);
            if(regular(candidate)) return candidate;
        }
        return data==null?null:new File(data,name);
    }
    private Run current(int max) throws IOException {
        File log=locate("ds2.log");
        File crash=locate("ds2-crash.txt");
        String session=new String(read(new File(history,"session"),META),StandardCharsets.UTF_8);
        if(session.isEmpty()) session="launch=unknown (no marker, possibly a previous build)\n";
        String info=session+"logBytes="+(regular(log)?log.length():-1)
                +" logModifiedMs="+(regular(log)?log.lastModified():0)
                +"\ncrashBytes="+(regular(crash)?crash.length():-1)
                +" crashModifiedMs="+(regular(crash)?crash.lastModified():0)+"\n";
        return new Run(info,read(crash,CRASH),read(log,max));
    }
    // Run only on a real game launch. Opening the launcher or exporting must never rotate.
    void beforeStart(String session) throws IOException {
        Files.createDirectories(history.toPath());
        Run run=current(MIB);
        if(run.hasEvidence()) {
            Run saved=load("previous");
            if(!run.same(saved)) {
                // Rotate complete files only. The live run plus four backups
                // remain available, with a separate slot for an older fault.
                String[] names={"previous","older-2","older-3","older-4"};
                for(int i=names.length-1;i>0;i--) {
                    File from=new File(history,names[i-1]);
                    if(regular(from))Files.move(from.toPath(),new File(history,names[i]).toPath(),
                            StandardCopyOption.ATOMIC_MOVE,StandardCopyOption.REPLACE_EXISTING);
                }
                archive("previous",run);
            }
            if(run.fault())archive("last-fault",run);
        }
        Files.write(new File(history,"session").toPath(),session.getBytes(StandardCharsets.UTF_8));
    }
    // Always run at export, even for history captured by an older launcher.
    // The WinSock banner logs a derived hostname as well as an IP. Drop whole
    // network and guest streams, not only the matched address.
    private static final java.util.regex.Pattern PRIVATE = java.util.regex.Pattern.compile(
            "\\[(?:network|winsock|net|guest-stdout|guest-stderr|env)\\]|winsock up"
            +"|(?:[0-9]{1,3}\\.){3}[0-9]{1,3}|(?:[a-f0-9]{2}[:-]){5}[a-f0-9]{2}"
            +"|(?:[a-f0-9]{1,4}:){3,}|(?:^|[\\s\\[=])(?:[a-f0-9]{1,4}:){0,2}:[:a-f0-9]+(?:%|\\b)"
            +"|/data/(?:user|data)/|/storage/|/sdcard/|[a-z]:[\\\\/]users[\\\\/](?!player[\\\\/])"
            +"|device[_-]?id|android[_-]?id|host[_ -]?name|\\bimei\\b|\\bssid\\b|env\\.txt|serial\\.txt"
            +"|solidshield|@(?:[a-z0-9_-]{1,63}\\.)+[a-z]{2,63}\\b");
    private static String filter(byte[] raw) throws IOException {
        StringBuilder text=new StringBuilder();
        boolean partial=false;
        int start=0;
        try(BufferedReader lines=new BufferedReader(new InputStreamReader(new ByteArrayInputStream(raw), StandardCharsets.UTF_8))) {
            String line;
            while ((line=lines.readLine())!=null) {
                // Capped snapshots can split a sensitive line at either end.
                if(line.equals("[report] ... middle omitted ...")) {
                    text.setLength(start);
                    text.append(line).append('\n');
                    partial=true;
                    continue;
                }
                start=text.length();
                if(partial) {partial=false;continue;}
                if(line.length()>16384)continue;
                line=line.replace("/storage/emulated/0/Android/data/io.github.ds2port/files","<app>");
                String lower=line.toLowerCase(java.util.Locale.ROOT);
                if (lower.contains("://") || lower.contains("bearer ") || lower.contains("password")
                        || lower.contains("authorization") || lower.contains("token=") || lower.contains("cookie:")
                        || lower.contains("secret=") || PRIVATE.matcher(lower).find())continue;
                text.append(line).append('\n');
            }
        }
        return text.toString();
    }
    static void entry(ZipOutputStream z,String path,String text) throws IOException {
        z.putNextEntry(new ZipEntry(path));
        z.write(text.getBytes(StandardCharsets.UTF_8));z.closeEntry();
    }
    private static void add(java.util.List<Run> list,Run run,String prefix,String title) {
        if(run==null || !run.hasEvidence())return;
        for(Run prior:list)if(run.same(prior))return;
        run.prefix=prefix;
        run.title=title;
        list.add(run);
    }
    java.util.List<Run> snapshot() {
        java.util.List<Run> runs=new java.util.ArrayList<>();
        try { add(runs,current(6*MIB),"","最近一次"); } catch(IOException|SecurityException ignored) {}
        add(runs,load("previous"),"previous/","上一次");
        for(int n=2;n<=4;n++)add(runs,load("older-"+n),"older-"+n+"/","更早");
        add(runs,load("last-fault"),"last-fault/","保留的异常");
        return runs;
    }
    static void export(OutputStream output,String report,java.util.List<Run> runs) throws IOException {
        try(ZipOutputStream zip=new ZipOutputStream(new BufferedOutputStream(output))) {
            zip.setLevel(1);
            entry(zip,"report.txt",report);
            for(Run run:runs)run.put(zip,runs.size()==1?"":run.prefix);
        }
    }
}
