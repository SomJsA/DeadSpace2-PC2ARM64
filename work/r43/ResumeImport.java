package io.github.ds2port;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.security.MessageDigest;
import java.util.*;
import java.util.zip.CRC32;

/** Exactly one writer. A checkpoint is an ordered prefix of 8 MiB (or end-of-file) blocks.
 * Unconfirmed tails never count. Re-open rechecks disk contents, not just the journal length. */
final class ResumeImport {
    static final int CHUNK=8*1024*1024, MAX_PLAN=192*1024, BUFFER=256*1024;
    static final long RESERVE=64L<<20;
    interface Report { void update(String step,String name,int file,int files,long here,long size,long done,long total)throws IOException; }
    static final class Conflict extends IOException { Conflict(String reason){super(reason);} }
    static final class Piece {
        final String name;
        final int number, size;
        final long at, fileLength, overall;
        Piece(String path,int index,long offset,long length,long start){
            name=path;number=index;at=offset;fileLength=length;overall=start;
            size=(int)Math.min(CHUNK,length-offset);
        }
    }
    final File live,base,dir,payload,journal;
    final String id;
    final byte[] manifest;
    final List<Piece> pieces=new ArrayList<>();
    final List<Long> crc=new ArrayList<>();
    final byte[] buffer=new byte[BUFFER];
    final Report report;
    long total;
    int count;
    boolean ready=false;
    static String digest(byte[] data)throws IOException{
        try{
            byte[] raw=MessageDigest.getInstance("SHA-256").digest(data);
            StringBuilder out=new StringBuilder();
            for(byte b:raw)out.append(Integer.toHexString((b&255)+256).substring(1));
            return out.toString();
        }catch(Exception e){throw new IOException(e);}
    }
    static File home(File live,boolean patch){
        return new File(live.getParentFile(),patch?".ds2-wifi-addons-v1":".ds2-wifi-base-v1");
    }
    static boolean exists(File live,boolean patch){return home(live,patch).isDirectory();}
    static long integer(String s)throws IOException{
        if(!s.matches("[0-9]{1,16}"))throw new IOException("清单数值无效");
        return Long.parseLong(s);
    }
    ResumeImport(File dest,File original,long limit,byte[] data,Report reporter)throws IOException{
        live=dest;base=original;manifest=data;report=reporter;
        if(data.length==0||data.length>MAX_PLAN)throw new IOException("文件清单长度异常");
        if(base!=null&&!ContentPacks.complete(base))throw new IOException("请先导入本体");
        dir=home(live,base!=null);payload=new File(dir,"payload");journal=new File(dir,"checks");
        Set<String> names=new HashSet<>();
        String[] lines=new String(data,StandardCharsets.UTF_8).split("\n",-1);
        if(lines.length>1024)throw new IOException("文件数过多");
        for(String row:lines){
            String[] p=row.split("\t",-1);
            if(p.length!=4||p[0].length()>240)throw new IOException("清单格式有误");
            String name=ContentPacks.canonical(p[0],base!=null);
            if(name==null||!name.equals(p[0])||!names.add(name))throw new IOException("文件名无效或重复");
            long size=integer(p[1]); integer(p[2]);
            if(integer(p[3])>0xffffffffL||size==0||size>(name.equals(ContentPacks.INI)?ContentPacks.MAX_INI:0xffffffffL))
                throw new IOException(name+" 大小异常");
            if(size>limit-total)throw new IOException("超过单次导入容量限制");
            count++;
            for(long pos=0;pos<size;pos+=CHUNK)pieces.add(new Piece(name,count,pos,size,total+pos));
            total+=size;
        }
        if(base==null){
            for(String f:ContentPacks.BASE)if(!names.contains(f))throw new IOException("缺少 "+f);
            if(!names.contains("movies/en/vt_01_01.vp6"))throw new IOException("缺少 movies/en/vt_01_01.vp6");
        }
        id=digest(data);
    }

    static void ordinary(File f,boolean directory)throws IOException{
        if(Files.isSymbolicLink(f.toPath())|| (f.exists() && (directory?!f.isDirectory():!f.isFile())))
            throw new IOException("暂存路径异常 "+f.getName());
    }
    static void ensureDir(File f)throws IOException {
        ordinary(f,true);
        if(!f.isDirectory()&&!f.mkdir())throw new IOException("不能创建暂存目录");
    }
    File file(Piece part)throws IOException {
        if(part.name.startsWith("movies/")){
            ensureDir(new File(payload,"movies"));
            ensureDir(new File(payload,"movies/en"));
        }
        File path=new File(payload,part.name);
        ordinary(path,false);
        return path;
    }
    static void ownedFile(File f)throws IOException{
        ordinary(f,false);
        if(f.exists()&&!f.delete())throw new IOException("无法清理本轮断点文件");
    }
    // Only a local confirmation in the launcher may forget an unfinished selection.
    static void clear(File dest,boolean patch)throws IOException{
        File d=home(dest,patch);
        ordinary(d,true);
        if(!d.isDirectory())return;
        File data=new File(d,"payload"),movies=new File(data,"movies"),en=new File(movies,"en");
        ordinary(data,true);ordinary(movies,true);ordinary(en,true);
        for(File root:new File[]{en,movies,data}){
            if(!root.exists())continue;
            File[] list=root.listFiles();
            if(list==null)throw new IOException("无法读取暂存目录");
            for(File p:list){
                String relative=(root.equals(en)?"movies/en/":"")+p.getName();
                if(root.equals(movies)||!relative.equals(ContentPacks.canonical(relative,patch)))
                    throw new IOException("暂存区含未知文件，未清理");
                ownedFile(p);
            }
            if(!root.delete())throw new IOException("断点目录无法撤销");
        }
        for(String n:new String[]{"checks","plan.tmp","plan"})ownedFile(new File(d,n));
        if(!d.delete())throw new IOException("暂存区仍有文件");
    }
    void space(long needed)throws IOException{
        long free=live.getParentFile().getUsableSpace();
        if(free<needed+RESERVE)throw new IOException("手机空间不足，还需要约 "+((needed+RESERVE+1048575)>>20)+" MiB，可用 "+(free>>20)+" MiB");
    }
    void open()throws IOException{
        if(ready){space(total-done());return;}
        ensureDir(dir);
        File plan=new File(dir,"plan");
        ordinary(plan,false);ordinary(journal,false);ordinary(payload,true);
        // A kill between successful activation and sidecar removal leaves no payload.
        if(plan.exists()&&!payload.exists()){ownedFile(journal);ownedFile(plan);}
        if(!plan.exists()){
            if(payload.exists()||journal.exists())throw new Conflict("断点不完整，请在手机清除本轮断点");
            space(total);
            File tmp=new File(dir,"plan.tmp");
            ordinary(tmp,false);
            try(FileOutputStream out=new FileOutputStream(tmp)){out.write(manifest);out.getFD().sync();}
            if(!tmp.renameTo(plan))throw new IOException("无法记录清单");
        }else if(plan.length()!=manifest.length||!Arrays.equals(manifest,Files.readAllBytes(plan.toPath()))){
            throw new Conflict("手机保留了另一套数据的进度。请选原目录，或在手机上清除本模式断点");
        }
        ensureDir(payload);
        crc.clear();
        try(RandomAccessFile saved=new RandomAccessFile(journal,"rw")){
            while(crc.size()<pieces.size()&&saved.getFilePointer()+4<=saved.length()){
                Piece p=pieces.get(crc.size());
                long expected=Integer.toUnsignedLong(saved.readInt());
                File f=file(p);
                if(f.length()<p.at+p.size)break;
                CRC32 check=new CRC32();
                try(RandomAccessFile in=new RandomAccessFile(f,"r")){
                    in.seek(p.at);
                    for(int pos=0;pos<p.size;){
                        int n=Math.min(p.size-pos,buffer.length);
                        in.readFully(buffer,0,n);check.update(buffer,0,n);pos+=n;
                        report.update("复核断点",p.name,p.number,count,p.at+pos,p.fileLength,p.overall+pos,total);
                    }
                }
                if(check.getValue()!=expected)break;
                crc.add(expected);
            }
            saved.setLength(crc.size()*4L);
        }
        // Drop only unverified bytes; no stale suffix may be committed.
        int i=crc.size();
        while(i<pieces.size()){
            Piece p=pieces.get(i);
            File f=file(p);
            if(f.length()>p.at)try(RandomAccessFile cut=new RandomAccessFile(f,"rw")){cut.setLength(p.at);}
            i+=(int)((p.fileLength-p.at+CHUNK-1)/CHUNK);
        }
        space(total-done());
        ready=true;
    }
    long done(){return crc.size()==pieces.size()?total:pieces.get(crc.size()).overall;}
    String reply(){
        StringBuilder s=new StringBuilder(id).append('\n');
        for(long c:crc)s.append(c).append('\n');
        return s.toString();
    }
    void receive(int index,long len,long expected,InputStream network)throws IOException{
        if(index!=crc.size()||index>=pieces.size())throw new Conflict("断点已变化，请重新连接");
        Piece p=pieces.get(index);
        if(len!=p.size||expected>0xffffffffL)throw new IOException("分块长度或校验值不匹配");
        File f=file(p);
        if(f.length()<p.at){ready=false;throw new Conflict("断点文件已变化，请重新连接");}
        CRC32 sum=new CRC32();
        // Coalesce short network reads into large writes to the Android storage layer.
        try(RandomAccessFile out=new RandomAccessFile(f,"rw")){
            if(out.length()!=p.at)out.setLength(p.at);
            out.seek(p.at);
            for(int pos=0;pos<p.size;){
                int want=Math.min(p.size-pos,buffer.length);
                int got=0;
                while(got<want){
                    int n=network.read(buffer,got,want-got);
                    if(n<=0)throw new EOFException("连接中断，已保留断点");
                    got+=n;
                }
                sum.update(buffer,0,want);
                out.write(buffer,0,want);pos+=want;
                if(pos<p.size)report.update("接收",p.name,p.number,count,p.at+pos,p.fileLength,p.overall+pos,total);
            }
            if(sum.getValue()!=expected)throw new IOException("CRC32 校验不一致，仅重传本块");
        }
        try(RandomAccessFile saved=new RandomAccessFile(journal,"rw")){
            saved.seek(index*4L);
            saved.writeInt((int)expected);
        }
        crc.add(expected);
        report.update("已校验",p.name,p.number,count,p.at+p.size,p.fileLength,p.overall+p.size,total);
    }
    String publish()throws IOException{
        if(crc.size()!=pieces.size())throw new IOException("尚有文件未传完");
        for(Piece p:pieces)if(p.at==0&&file(p).length()!=p.fileLength)throw new IOException("文件大小有变 "+p.name);
        String ok=DataImport.activate(payload,live,base);
        try{clear(live,base!=null);}catch(IOException ignored){} // next open handles interrupted metadata cleanup
        return ok;
    }
}