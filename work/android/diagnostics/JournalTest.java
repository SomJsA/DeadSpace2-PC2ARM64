package io.github.ds2port;

import java.io.*;
import java.nio.file.Files;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.zip.*;

public class JournalTest {
    static int count;
    static void ok(boolean v) { if(!v)throw new AssertionError("check "+(count+1)); count++; }
    static byte[] utf(String s) {return s.getBytes(StandardCharsets.UTF_8);}
    static void save(File base,String name,String value)throws Exception {
        Files.write(new File(base,name).toPath(),utf(value));
    }
    static Map<String,String> report(GameJournal j)throws Exception {
        ByteArrayOutputStream b=new ByteArrayOutputStream();
        GameJournal.export(b,"summary",j.snapshot());
        Map<String,String> map=new HashMap<>();
        try(ZipInputStream zip=new ZipInputStream(new ByteArrayInputStream(b.toByteArray()))) {
            for(ZipEntry entry;(entry=zip.getNextEntry())!=null;) {
                ByteArrayOutputStream out=new ByteArrayOutputStream();
                byte[] buf=new byte[8192];int n;
                while((n=zip.read(buf))>0)out.write(buf,0,n);
                ok(map.put(entry.getName(),out.toString("UTF-8"))==null);
            }
        }
        return map;
    }
    static byte[] num(long i) {
        ByteArrayOutputStream b=new ByteArrayOutputStream();
        while(i>=128){b.write((int)i|128);i>>>=7;}b.write((int)i);
        return b.toByteArray();
    }
    static byte[] seq(byte[]...fields) throws IOException {
        ByteArrayOutputStream b=new ByteArrayOutputStream();
        for(byte[] f:fields)b.write(f);
        return b.toByteArray();
    }
    static byte[] data(int tag,byte[] val)throws IOException{return seq(num(tag*8+2),num(val.length),val);}
    static byte[] val(int k,int i)throws IOException{return seq(num(k*8),num(i));}
    static String trace(byte[] bytes)throws IOException{return TraceFrames.summary(new ByteArrayInputStream(bytes),77);}
    public static void main(String[] args)throws Exception {
        File dir=new File(args[0]), game=new File(dir,"game"),priv=new File(dir,"private");
        ok(game.mkdir()&&priv.mkdir());
        String log="ds2.log",crash="ds2-crash.txt";
        GameJournal j=new GameJournal(game,priv);
        ok(report(j).size()==1);
        ok(report(new GameJournal(null,priv)).size()==1);
        save(game,crash,"Native crash: SIGSEGV\nGuest function: 0x00abc000\n");
        save(game,log,"[env] KEY=privateText\n[void] scene DLC#1\nhttp://privateText\n[void] secret=privateText\n[net] token=privateText\n");
        save(game,"ds_slot_01.deadspace2saved","privateText");
        save(game,"env.txt","privateText");
        Map<String,String> old=report(j);
        ok(!old.toString().contains("privateText")&&old.size()==4);
        ok(old.get(log).equals("[void] scene DLC#1\n"));
        ok(old.get(crash).contains("SIGSEGV"));
        ok(!new File(priv,"ds2-exits").exists());
        String sensitive="[network] WinSock up 10.23.45.67 privateText\n[NETwork] host privateText\n"
                +"[guest-stdout] privateText\n[guest-stderr] privateText\n"
                +"peer=10.23.45.67 privateText\nhostName=privateText\npeer=fe80::1%wlan0 privateText\n"
                +"[void] privateText a8:11:22:33:44:55\nread /data/user/0/privateText\n"
                +"read C:\\Users\\privateText\\log.txt\nmail privateText@example.invalid\n"
                +"read /storage/emulated/0/privateText\n[void] serial.txt privateText\n"
                +"[void] FATAL: guest trap at 00400000\n[report] ... middle omitted ...\nprivateText\n";
        save(game,log,sensitive+"[void] scene DLC#1\n");
        save(game,crash,sensitive+"Native crash: SIGSEGV\nGuest function: 0x00abc000\n");
        Map<String,String> cleaned=report(j);
        ok(!cleaned.toString().contains("privateText") && cleaned.get(log).contains("scene DLC#1"));
        ok(cleaned.get(crash).contains("0x00abc000") && cleaned.get(crash).contains("SIGSEGV"));
        if(args.length>1) {
            try(ZipFile sample=new ZipFile(args[1])) {
                try(InputStream in=sample.getInputStream(sample.getEntry("ds2.log"))) {
                    Files.copy(in,new File(game,log).toPath(),java.nio.file.StandardCopyOption.REPLACE_EXISTING);
                }
            }
            String actual=report(j).get(log);
            ok(!actual.contains("WinSock up")&&!actual.contains("[network]")&&!actual.contains("[guest-stdout]"));
            ok(actual.contains("Severed episode registered")&&actual.contains("ds_slot_02.deadspace2saved"));
            ok(!actual.matches("(?s).*\\d+\\.\\d+\\.\\d+\\.\\d+.*")&&actual.contains("<app>"));
            save(game,log,sensitive+"[void] scene DLC#1\n");
        }
        j.beforeStart("test2\n");
        save(game,log,"DLC#2");save(game,crash,"Clean exit\n");
        Map<String,String> r=report(j);
        ok(r.size()==7&&r.get("previous/"+crash).contains("SIGSEGV"));
        ok(r.get("previous/run.txt").contains("unknown")&&r.get("run.txt").startsWith("test2"));
        ok(!r.toString().contains("privateText"));
        j.beforeStart("test3\n");
        save(game,log,"test3");save(game,crash,"");
        r=report(j);
        ok(r.size()==10 && r.get("older-2/"+crash).contains("SIGSEGV") && !r.toString().contains("privateText") && r.get("previous/"+log).startsWith("DLC#2"));
        StringBuilder large=new StringBuilder("HEAD\n");
        for(int i=0;i<99000;i++)large.append("0123456789abcdef 0123456789abcdef 0123456789abcdef 0123456789abcdef\n");
        large.append("[void] FATAL: guest trap at 00400000\nTAIL\n");
        save(game,log,large.toString());
        String sample=report(j).get(log);
        ok(sample.startsWith("HEAD")&&sample.endsWith("TAIL\n")&&sample.contains("middle omitted")&&sample.length()<=6*GameJournal.MIB);
        j.beforeStart("test4\n");
        save(game,log,"run4");j.beforeStart("test5\n");save(game,log,"run5");
        r=report(j);
        ok(r.get("older-2/"+log).endsWith("TAIL\n")&&r.get("older-2/"+log).length()<=GameJournal.MIB);
        ok(r.get("previous/"+log).startsWith("run4"));
        ok(new File(game,"ds_slot_01.deadspace2saved").length()==11);
        for(int x=6;x<=9;x++) {
            j.beforeStart("test"+x+"\n");
            save(game,log,"run"+x);
        }
        List<GameJournal.Run> history=j.snapshot();
        ok(history.size()==6&&"last-fault/".equals(history.get(5).prefix));
        ok(!report(j).toString().contains("privateText"));
        GameJournal.Run chosen=history.get(1);
        long when=chosen.stamp;
        ReportChoices.Exit near=new ReportChoices.Exit(when+588,654,true,"native tid=42 signal=11 code=2\n");
        ReportChoices.Exit other=new ReportChoices.Exit(when+9000,321,true,"pid=321\n");
        List<ReportChoices.Choice> choices=ReportChoices.list(Collections.singletonList(chosen),Arrays.asList(other,near));
        ok(choices.size()==3 && choices.get(0).scope.equals("exit"));
        ReportChoices.Choice one=choices.get(1);
        ok(one.title.contains("上一次") && one.detail.contains("相近退出"));
        ok(one.history().contains("tid=42") && !one.history().contains("pid=321"));
        ok(choices.get(2).scope.equals("all") && choices.get(2).exits.size()==2);
        GameJournal.Run marked=new GameJournal.Run("pid=654 startMs="+(when-1000)+" logModifiedMs="+when+"\n",utf(""),utf("only"));
        choices=ReportChoices.list(Collections.singletonList(marked),Arrays.asList(other,near));
        ok(choices.get(1).title.contains("异常") && choices.get(1).history().contains("pid-and-time"));
        ok(ReportChoices.list(Collections.emptyList(),Collections.emptyList()).size()==1);
        ok(!ReportChoices.list(Collections.singletonList(marked),Collections.singletonList(other)).get(1).history().contains("pid=321"));
        j.beforeStart("newer\n");save(game,log,"later");
        ByteArrayOutputStream single=new ByteArrayOutputStream();
        GameJournal.export(single,one.history(),one.runs);
        try(ZipInputStream zip=new ZipInputStream(new ByteArrayInputStream(single.toByteArray()))) {
            int n=0;
            for(ZipEntry e;(e=zip.getNextEntry())!=null;n++) {
                ok(!e.getName().contains("/"));
                if("ds2.log".equals(e.getName())) {
                    byte[] raw=new byte[512];int length=zip.read(raw);
                    ok(new String(raw,0,length,StandardCharsets.UTF_8).equals("run8\n"));
                }
            }
            ok(n==4);
        }
        byte[] frame=seq(val(1,0x35f7890),data(6,utf("/data/app/privateText/libds2.so")),data(8,utf("cabba9e9")));
        byte[] thread=seq(data(2,utf("privateText")),data(4,frame),data(5,utf("privateText")));
        byte[] tomb=seq(data(16,seq(val(1,99),data(2,thread))),data(16,seq(data(2,thread),val(1,78))),val(5,77),val(6,78),data(10,seq(val(1,11),val(3,2))));
        String s=trace(tomb);
        ok(s.contains("tid=78 signal=11 code=2")&&s.contains("#0 libds2.so rel_pc=0x35f7890 build=cabba9e9"));
        ok(!s.contains("privateText")&&!s.contains("#1 "));
        ok(trace(seq(tomb,val(5,6))).equals("trace=no-match\n"));
        ok(trace(new byte[7*GameJournal.MIB]).contains("too-large"));
        for(int n=0;n<tomb.length;n++)try{trace(Arrays.copyOf(tomb,n));}catch(IOException e){}
        Random rand=new Random(42);
        for (int i=0;i<1000;i++) {
            byte[] malformed=new byte[rand.nextInt(300)];rand.nextBytes(malformed);
            try{trace(malformed);}catch(IOException e){}
        }
        System.out.println("PASS "+count+" checks: no files, older build, fault retention, privacy, five slots, time and PID matching, selection isolation, caps, protobuf selection + truncations + 1000 malformed inputs");
    }
}
