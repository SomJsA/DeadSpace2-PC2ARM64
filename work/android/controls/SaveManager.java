package io.github.ds2port;

import java.io.*;
import java.nio.*;
import java.nio.channels.*;
import java.nio.charset.*;
import java.nio.file.*;
import java.security.*;
import java.util.*;
import java.util.regex.*;
import java.util.zip.*;

/** The save body is opaque. Only the two display labels before 20CM may change. */
final class SaveManager {
    static final int SLOTS=20, SIZE=420288, NOTE=240;
    static final String EXT=".deadspace2saved";
    static String number(int n){ return String.format(Locale.ROOT,"%02d",n); }
    static String name(int n){ return "ds_slot_"+number(n)+EXT; }
    static void require(boolean ok, String problem) throws IOException {
        if (!ok) throw new IOException(problem);
    }
    private static void range(int n) throws IOException {require(n>=1 && n<=SLOTS,"仅支持 01 至 20 号槽位");}
    private static final int[] TABLE=new int[256];
    static {
        for (int i=0;i<256;i++){
            int x=i<<24;
            for(int j=0;j<8;j++) x=(x<<1)^(x<0?0x04c11db7:0);
            TABLE[i]=x;
        }
    }
    private static int check(byte[] b,int start,int length){
        int x=~ByteBuffer.wrap(b).getInt(start);
        for(int i=start+4;i<start+length;i++) x=TABLE[x>>>24]^((x<<8)|(b[i]&255));
        return ~x;
    }
    static String sha(byte[] b) {
        try {
            byte[] hash=MessageDigest.getInstance("SHA-256").digest(b);
            StringBuilder s=new StringBuilder();
            for(byte v:hash) s.append(Integer.toHexString(256+(v&255)).substring(1));
            return s.toString();
        } catch(NoSuchAlgorithmException e){throw new AssertionError(e);}
    }
    private static String ascii(byte[] b,int start,int max) {
        int end=start;
        while(end<start+max && b[end]!=0) end++;
        return new String(b,start,end-start,StandardCharsets.US_ASCII);
    }
    private static int end(byte[] b,int start) throws IOException {
        for (int i=start;i<start+0x800;i+=2) if(b[i]==0 && b[i+1]==0)return i;
        throw new IOException("存档标题字段异常");
    }
    private static String field(byte[] b,int start) throws IOException {
        int stop=end(b,start);
        // The Chinese PC translation sign-extends individual UTF-8 bytes into WCHARs.
        byte[] low=new byte[(stop-start)/2];
        boolean narrow=true;
        for(int i=0;i<low.length;i++){
            low[i]=b[start+i*2];
            int hi=b[start+i*2+1];
            if((hi!=0 && hi!=-1) || low[i]==0)narrow=false;
        }
        String s=null;
        if(narrow) try {s=StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(low)).toString();}
        catch (CharacterCodingException ignored){}
        if(s==null)s=new String(b,start,stop-start,StandardCharsets.UTF_16LE);
        return s.replaceAll("[\\p{Cntrl}\\p{Cf}]"," ").trim()
                .replaceAll("(?<=[一-鿿]) +(?=[一-鿿])","").replaceAll("第 +([0-9]+)章","第$1章");
    }
    private static int label(byte[] b,int start,String prefix,int replacement) throws IOException {
        int stop=end(b,start);
        byte[] pre=prefix.getBytes(StandardCharsets.UTF_16LE);
        for(int i=0;i<pre.length;i++) require(b[start+i]==pre[i],"无法识别存档槽位标签");
        int pos=start+pre.length, p=pos, slot=0;
        while(p<stop && b[p+1]==0 && b[p]>='0' && b[p]<='9'){
            require(p-pos<4,"槽位编号过长");
            slot=10*slot+b[p]-'0'; p+=2;
        }
        require(p==stop || (b[p]==' ' && b[p+1]==0),"存档槽位格式不兼容");
        range(slot);
        if(replacement!=0 && replacement!=slot){
            byte[] digits=Integer.toString(replacement).getBytes(StandardCharsets.UTF_16LE);
            int diff=digits.length-(p-pos);
            require(stop+2+diff<=start+0x800,"槽位标签空间不足");
            System.arraycopy(b,p,b,p+diff,stop+2-p);
            System.arraycopy(digits,0,b,pos,digits.length);
            if(diff<0)Arrays.fill(b,stop+2+diff,stop+2,(byte)0);
        }
        return slot;
    }
    static final class Item {
        private final byte[] bytes;
        final String title, time, checkpoint, campaign, hash;
        final int slot;
        final boolean cleared;
        Item(byte[] raw) throws IOException {
            require(raw.length==SIZE,"存档大小不符，应为 420288 字节");
            byte[] b=bytes=raw.clone();
            ByteBuffer le=ByteBuffer.wrap(b).order(ByteOrder.LITTLE_ENDIAN);
            require(ascii(b,0,4).equals("RGMH") && le.getInt(4)==1 && le.getInt(8)==0x2028 &&
                    field(b,0x28).equals("Dead Space 2") && ascii(b,0x2028,4).equals("NMSD") &&
                    le.getInt(0x202c)==1 && le.getInt(0x2030)==0x80c,"不支持的存档文件头");
            slot=label(b,0x828,"Dead Space 2: SG ",0);
            require(label(b,0x2034,"SG ",0)==slot,"存档内的两处槽号不一致");
            int used=le.getInt(0x28bc);
            require(ascii(b,0x2834,4).equals("20CM") && le.getInt(0x2838)==SIZE-0x2834 &&
                    le.getInt(0x283c)==368 && le.getInt(0x2840)==409600 && used>0 && used<=409600,"进度数据长度异常");
            int h=0;
            for(int i=0x2850;i<0x29c0+used;i++) h=h*0x1003f+((i>=0x2854 && i<0x2858)?0:(b[i]&255));
            require(le.getInt(0x2844)==check(b,0x2850,368) && le.getInt(0x2848)==check(b,0x29c0,409600)
                    && le.getInt(0x284c)==check(b,0x2834,24) && h==le.getInt(0x2854),"进度校验失败，文件可能已损坏");
            String world=ascii(b,0x2858,32);
            require((world.equals("ds_2") || world.equals("pdlc1_ch01_mng")) &&
                    ascii(b,0x2878,32).equals(world+".str"),"不支持此战役的存档");
            campaign=world.equals("ds_2")?"主线":"Severed · DLC";
            title=field(b,0x1028);
            time=field(b,0x1828);
            checkpoint=ascii(b,0x28a0,8).replaceAll("[^ -~]","?");
            cleared=b[0x28a8]!=0;
            hash=sha(b);
        }
        String heading(){return campaign+"  ·  "+title;}
        Item at(int target) throws IOException {
            range(target);
            if(target==slot)return this;
            byte[] copy=bytes.clone();
            label(copy,0x828,"Dead Space 2: SG ",target);
            label(copy,0x2034,"SG ",target);
            return new Item(copy);
        }
        byte[] raw(){return bytes.clone();}
    }
    private static byte[] limited(InputStream in,int limit) throws IOException {
        require(in!=null,"文件提供方未返回数据");
        ByteArrayOutputStream result=new ByteArrayOutputStream();
        byte[] tmp=new byte[16384];
        int n;
        while((n=in.read(tmp))!=-1){
            require(n>0 && result.size()+n<=limit,"文件过大或读取失败");
            result.write(tmp,0,n);
        }
        return result.toByteArray();
    }
    static final class Transfer {
        final Item item;
        final String note;
        Transfer(Item x,String s){item=x;note=s;}
        byte[] pack() throws IOException {
            ByteArrayOutputStream out=new ByteArrayOutputStream();
            try(ZipOutputStream zip=new ZipOutputStream(out)){
                zip.putNextEntry(new ZipEntry(name(item.slot)));
                zip.write(item.bytes); zip.closeEntry();
                zip.putNextEntry(new ZipEntry("note.txt"));
                zip.write(clean(note).getBytes(StandardCharsets.UTF_8)); zip.closeEntry();
            }
            return out.toByteArray();
        }
    }
    private static String clean(String s) throws IOException {
        require(s!=null && s.length()<=NOTE && s.indexOf('\0')<0,"备注须在 240 字以内");
        return s.trim();
    }
    static Transfer decode(InputStream in) throws IOException {
        byte[] data=limited(in,SIZE+32768);
        if(!ascii(data,0,Math.min(2,data.length)).equals("PK"))return new Transfer(new Item(data),null);
        // Bounded, never extract paths and never accept unknown entries.
        Item item=null;
        String note=null;
        try(ZipInputStream zip=new ZipInputStream(new ByteArrayInputStream(data))){
            ZipEntry e;
            while((e=zip.getNextEntry())!=null){
                String k=e.getName();
                if(k.equals("note.txt") && note==null){
                    note=clean(StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(limited(zip,NOTE*4))).toString());
                }else if(item==null && k.matches("ds_slot_[0-9]{2}\\.deadspace2saved")){
                    item=new Item(limited(zip,SIZE));
                    require(k.equals(name(item.slot)),"备份中的文件名与槽号不一致");
                }else throw new IOException("请选择单份存档或启动器导出的带备注备份");
            }
        }
        require(item!=null && note!=null,"备份缺少存档或备注");
        return new Transfer(item,note);
    }

    // A non-blocking process lock also covers the native host, which runs in :game.
    static final class Lease implements Closeable {
        private final RandomAccessFile handle;
        private final FileLock lock;
        Lease(File internal) throws IOException {
            handle=new RandomAccessFile(new File(internal,"ds2-saves.lock"),"rw");
            try {
                lock=handle.getChannel().tryLock();
                require(lock!=null,"请先退出游戏或关闭存档管理");
            } catch(IOException | RuntimeException ex) {
                handle.close();
                throw new IOException("存档正在使用，退出游戏后再试",ex);
            }
        }
        public void close(){try{handle.close();}catch(IOException ignored){}}
    }
    private final File data,privateRoot;
    SaveManager(File data,File internal) {
        this.data=data;
        privateRoot=new File(internal,"save-manager-v1");
    }
    private File find(int slot,boolean create) throws IOException {
        range(slot);
        File root=SaveStorage.directory(data,create);
        if(root==null)return null;
        String key=name(slot);
        File[] matches=root.listFiles((parent,k)->key.equalsIgnoreCase(k));
        require(matches!=null && matches.length<=1,"目录不可读或有重名槽位");
        File f=matches.length==0?new File(root,key):matches[0];
        require(!Files.isSymbolicLink(f.toPath()) && (!f.exists() || f.isFile()),"该槽位被其他文件占用");
        return f;
    }
    private static byte[] read(File file,int limit) throws IOException {
        try(InputStream in=new FileInputStream(file)){return limited(in,limit);}
    }
    private static Item current(File f,int slot) throws IOException {
        if(f==null || !f.exists())return null;
        Item item=new Item(read(f,SIZE));
        require(item.slot==slot,"文件名与内部槽号不符");
        return item;
    }
    private File prior(int slot){return new File(privateRoot,"previous-"+number(slot)+".sav");}
    private File notes(Item it){return new File(privateRoot,it.hash+".txt");}
    String note(Item it) throws IOException {
        File f=notes(it);
        return f.exists()?new String(read(f,NOTE*4),StandardCharsets.UTF_8):"";
    }
    private static void atomic(File target,byte[] bytes) throws IOException {
        File parent=target.getParentFile();
        require(parent.isDirectory() || parent.mkdirs(),"无法创建存储目录");
        File tmp=File.createTempFile(".ds2-writing-",".tmp",parent);
        try{
            try(FileOutputStream out=new FileOutputStream(tmp)){
                out.write(bytes);out.getFD().sync();
            }
            require(Arrays.equals(bytes,read(tmp,bytes.length)),"写入后复核失败");
            Files.move(tmp.toPath(),target.toPath(),StandardCopyOption.REPLACE_EXISTING,StandardCopyOption.ATOMIC_MOVE);
        } finally {if(tmp.exists())tmp.delete();}
    }
    static final class Slot {
        final int n;
        Item item,previous;
        long modified;
        String note="",problem="",historyWarning="";
        Slot(int n){this.n=n;}
        boolean empty(){return item==null && problem.isEmpty();}
        String revision(){return item!=null?item.hash:empty()?"":"blocked";}
        String summary(){return number(n)+"   "+(item!=null?item.heading():empty()?"空槽":"不可覆盖 · "+problem);}
    }
    Slot inspect(int n){
        Slot s=new Slot(n);
        try {
            File f=find(n,false);
            s.item=current(f,n);
            if(s.item!=null){s.modified=f.lastModified();s.note=note(s.item);}
        }catch(IOException e){s.problem=e.getMessage()==null?"无法读取文件":e.getMessage();}
        try{s.previous=current(prior(n),n);}
        catch(IOException e){s.historyWarning="上份备份读取失败";}
        return s;
    }
    Slot[] scan(){
        Slot[] list=new Slot[SLOTS];
        for(int n=1;n<=SLOTS;n++)list[n-1]=inspect(n);
        return list;
    }
    private static void unchanged(Item item,String expected) throws IOException {
        require((item==null?"":item.hash).equals(expected),"槽位已变化，请重新打开存档管理");
    }
    void saveNote(Item item,String text) throws IOException {
        unchanged(current(find(item.slot,false),item.slot),item.hash);
        atomic(notes(item),clean(text).getBytes(StandardCharsets.UTF_8));
    }
    // expected is the revision shown in the confirmation, empty only for an empty slot.
    Item place(Transfer src,int n,String expected) throws IOException {
        Item dest=src.item.at(n);
        String memo=src.note==null?note(src.item):clean(src.note);
        File target=find(n,true);
        Item old=current(target,n);
        unchanged(old,expected);
        if(old!=null && !old.hash.equals(dest.hash))atomic(prior(n),old.bytes);
        if(old==null || !old.hash.equals(dest.hash)){
            File fresh=find(n,false);
            require(target.equals(fresh),"存档文件名已变化");
            unchanged(current(fresh,n),expected);
            atomic(target,dest.bytes);
            unchanged(current(target,n),dest.hash);
        }
        if(!memo.isEmpty() && !memo.equals(note(dest))){
            try {atomic(notes(dest),memo.getBytes(StandardCharsets.UTF_8));}
            catch(IOException e){throw new IOException("进度已保存，但备注写入失败，请重新编辑备注",e);}
        }
        return dest;
    }
}
