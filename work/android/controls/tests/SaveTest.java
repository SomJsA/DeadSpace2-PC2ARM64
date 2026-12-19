package io.github.ds2port;
import java.io.*;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.zip.*;
import static io.github.ds2port.SaveManager.*;

public final class SaveTest {
    interface Op {void go() throws Exception;}
    static int blocked;
    static void reject(Op call) throws Exception {
        try {call.go();throw new AssertionError("unexpected success");}
        catch(IOException expected){blocked++;}
    }
    static void check(boolean ok){if(!ok)throw new AssertionError();}
    static Transfer from(byte[] bytes)throws IOException {return decode(new ByteArrayInputStream(bytes));}
    static void writeWide(byte[] data,int at,String text){
        byte[] encoded=(text+"\0").getBytes(StandardCharsets.UTF_16LE);
        System.arraycopy(encoded,0,data,at,encoded.length);
    }
    public static void main(String[] args)throws Exception{
        File test=new File(args[0]), internal=new File(test,"private"), ext=new File(test,"ext");
        check(internal.mkdir() && ext.mkdir());
        SaveManager store=new SaveManager(ext,internal);
        int count=0,dlc=0,clear=0,pairs=0;
        Item main=null,other=null;
        for(int i=1;i<args.length;i++){
            Path path=Paths.get(args[i]);
            byte[] raw=Files.readAllBytes(path);
            Item it=from(raw).item;
            check(it.hash.equals(sha(raw)) && name(it.slot).equals(path.getFileName().toString()));
            if(it.campaign.contains("DLC"))dlc++;
            if(it.cleared)clear++;
            check(!it.title.contains("�") && it.title.contains(it.cleared?"已通关":"章") && it.time.contains("已游玩"));
            if(it.slot==15)main=it;
            if(it.slot==20)other=it;
            for(int n=1;n<=SLOTS;n++){
                Item moved=it.at(n);
                check(moved.slot==n && moved.title.equals(it.title) && moved.time.equals(it.time));
                byte[] after=moved.raw();
                for(int j=0;j<raw.length;j++)
                    if(raw[j]!=after[j]) check((j>=0x828&&j<0x1028)||(j>=0x2034&&j<0x2834));
                check(moved.at(it.slot).hash.equals(it.hash));
                pairs++;
            }
            count++;
        }
        check(count==26 && dlc==5 && clear==2);
        final Item a=main,b=other;
        check(a.title.contains("第5章") && a.checkpoint.equals("CALHOUN1"));
        System.out.println("PASS fixtures="+count+" DLC="+dlc+" cleared="+clear+" retarget/roundtrip="+pairs);
        System.out.println("SG015 -> SG002 "+a.at(2).hash+" "+a.title+" "+a.time);
        for(int pos:new int[]{0,8,0x28,0x2028,0x203a,0x2834,0x2844,0x2848,0x284c,0x2854,0x28bc,0x29c0,SIZE-1}){
            byte[] d=a.raw();d[pos]^=4;
            reject(()->from(d));
        }
        reject(()->from(new byte[SIZE-1]));reject(()->from(new byte[SIZE+1]));
        reject(()->from(new byte[SIZE+40000]));
        reject(()->a.at(0));reject(()->a.at(21));
        reject(()->from(new byte[0]));
        byte[] english=a.raw();
        writeWide(english,0x1028,"Chapter 5 - Normal");
        writeWide(english,0x1828,"Time Played: 1:46:57 - Rd: 1");
        writeWide(english,0x2034,"SG 15 (Chapter 5)");
        Item localized=from(english).item.at(1);
        check(localized.title.equals("Chapter 5 - Normal") && localized.time.startsWith("Time Played"));
        writeWide(english,0x1028,"第 5章 - 普 通");
        check(from(english).item.title.equals("第5章 - 普通"));
        System.out.println("PASS synthetic English and UTF-16 labels");
        Transfer imported=new Transfer(a,"测试 15\n第二行");
        Transfer back=from(imported.pack());
        check(back.note.equals(imported.note)&&a.hash.equals(back.item.hash));
        ByteArrayOutputStream obj=new ByteArrayOutputStream();
        try(ZipOutputStream z=new ZipOutputStream(obj)){
            z.putNextEntry(new ZipEntry("../note.txt"));z.write(1);z.closeEntry();
        }
        reject(()->from(obj.toByteArray()));
        ByteArrayOutputStream tooMuch=new ByteArrayOutputStream();
        try(ZipOutputStream z=new ZipOutputStream(tooMuch)){
            z.putNextEntry(new ZipEntry(name(a.slot)));z.write(a.raw());z.closeEntry();
            z.putNextEntry(new ZipEntry("note.txt"));z.write(new byte[2000]);z.closeEntry();
        }
        reject(()->from(tooMuch.toByteArray()));
        check(store.scan()[0].empty() && ext.list().length==0);
        try(Lease lease=new Lease(internal)){reject(()->new Lease(internal));}
        try(Lease lease=new Lease(internal)){
            Item moved=store.place(back,2,"");
            check(store.inspect(2).note.equals(imported.note));
            check(!store.inspect(2).empty() && store.inspect(15).empty());
            reject(()->store.place(new Transfer(b,null),2,""));
            check(store.inspect(2).item.hash.equals(moved.hash));
            store.saveNote(moved,"本地备注");
            Item copy=store.place(new Transfer(moved,null),15,"");
            check(store.inspect(15).note.equals("本地备注") && copy.hash.equals(a.hash));
            store.saveNote(copy,"独立备注");
            check(store.inspect(2).note.equals("本地备注"));
            Item different=store.place(new Transfer(b,null),2,moved.hash);
            check(store.inspect(2).note.isEmpty());
            check(store.inspect(2).previous.hash.equals(moved.hash));
            reject(()->store.saveNote(moved,"过期"));
            reject(()->store.place(back,2,moved.hash));
            Item restored=store.place(new Transfer(store.inspect(2).previous,null),2,different.hash);
            check(restored.hash.equals(moved.hash)&&store.inspect(2).note.equals("本地备注"));
            check(store.inspect(2).previous.hash.equals(different.hash));
            Path f=SaveStorage.directory(ext,false).toPath().resolve(name(3));
            Files.write(f,new byte[]{1,2,3});
            check(!store.inspect(3).empty() && store.inspect(3).item==null);
            reject(()->store.place(imported,3,""));
            check(Files.size(f)==3);
            check(f.getParent().toFile().list().length==3);
            store.saveNote(restored,"");
            check(store.inspect(2).note.isEmpty() && store.inspect(2).item.hash.equals(restored.hash));
            Files.write(f,a.raw());
            check(!store.inspect(3).empty() && store.inspect(3).item==null);
            reject(()->store.place(imported,3,""));
            check(Arrays.equals(Files.readAllBytes(f),a.raw()));
            Path blocked=f.getParent().resolve(name(4));
            Files.createDirectory(blocked);
            reject(()->store.place(imported,4,""));
            check(Files.isDirectory(blocked));
        }
        System.out.println("PASS notes, ZIP, raw, lock, stale/invalid protection, previous and restore; rejected="+blocked);
        if(System.getProperty("ds2.device")!=null){
            Path sample=Paths.get(System.getProperty("ds2.device"));
            Transfer archive=from(Files.readAllBytes(sample.resolve("DS2-slot-02.zip")));
            check(archive.note.equals("DS2-t1-15"));
            check(archive.item.hash.equals(a.at(2).hash));
            check(Arrays.equals(archive.item.raw(),Files.readAllBytes(sample.resolve(name(2)))));
            Item moved=store.place(archive,6,"");
            check(moved.at(15).hash.equals(a.hash) && store.inspect(6).note.equals(archive.note));
            System.out.println("PASS Android ZIP from SG02 replayed in isolated JVM SG06, note and SG15 hash verified");
        }
    }
}
