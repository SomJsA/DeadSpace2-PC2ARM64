package io.github.ds2port;

import java.io.*;
import java.nio.charset.StandardCharsets;

/** Minimal bounded reader of debuggerd/proto/tombstone.proto. Never export raw dumps. */
final class TraceFrames {
    private static final int LIMIT=6*1024*1024;
    private static final class Reader {
        final byte[] bytes;
        int at, end, key, start, stop;
        long value;
        Reader(byte[] bytes,int at,int end) {this.bytes=bytes;this.at=at;this.end=end;}
        Reader child() {return new Reader(bytes,start,stop);}
        private long varint() throws IOException {
            long result=0;
            for(int i=0;i<64 && at<end;i+=7) {
                int c=bytes[at++]&255;
                if(i==63 && c>1)break;
                result|=(long)(c&127)<<i;
                if(c<128)return result;
            }
            throw new IOException("Invalid varint");
        }
        boolean next() throws IOException {
            if(at==end)return false;
            long tag=varint();
            if(tag<8 || tag>0xffffffffL) throw new IOException("Bad tag");
            key=(int)tag; value=0;
            long len=0;
            switch(key&7) {
                case 0:value=varint();break;
                case 1:len=8;break;
                case 2:len=varint();break;
                case 5:len=4;break;
                default:throw new IOException("Unknown wire type");
            }
            if(len<0 || len>end-at)throw new IOException("Truncated field");
            start=at;stop=at+=(int)len;return true;
        }
        String string(int max) {
            return stop-start>max?"":new String(bytes,start,stop-start,StandardCharsets.US_ASCII);
        }
    }
    private static String frame(Reader in) throws IOException {
        String file="", build="";
        long pc=0;
        while(in.next()) {
            if(in.key==8)pc=in.value;
            if(in.key==50)file=in.string(2048);
            if(in.key==66)build=in.string(128);
        }
        file=file.substring(file.lastIndexOf('/')+1);
        if(!file.matches("[a-zA-Z0-9_.+-]{1,100}\\.so"))file="other";
        if (!build.matches("[0-9A-Fa-f]{8,128}"))build="-";
        return file+" rel_pc=0x"+Long.toHexString(pc)+" build="+build;
    }
    static String summary(InputStream input,int expectedPid) throws IOException {
        if(input==null)return "trace=unavailable\n";
        ByteArrayOutputStream data=new ByteArrayOutputStream();
        byte[] block=new byte[16384];
        for(int n;(n=input.read(block))>0;) {
            if(data.size()+n>LIMIT)return "trace=too-large\n";
            data.write(block,0,n);
        }
        byte[] bytes=data.toByteArray();
        Reader root=new Reader(bytes,0,bytes.length);
        int pid=0,tid=0,signal=0,code=0;
        while(root.next()) {
            if(root.key==40)pid=(int)root.value;
            if(root.key==48)tid=(int)root.value;
            if(root.key==82) {
                Reader s=root.child();
                while(s.next()) {
                    if(s.key==8)signal=(int)s.value;
                    if(s.key==24)code=(int)s.value;
                }
            }
        }
        if(pid!=expectedPid || tid<=0 || pid<=0)return "trace=no-match\n";
        StringBuilder text=new StringBuilder("native tid="+tid+" signal="+signal+" code="+code+"\n");
        root.at=0;
        while(root.next()) {
            if(root.key!=130)continue;
            Reader entry=root.child(), thread=null;
            int threadKey=0;
            while(entry.next()) {
                if(entry.key==8)threadKey=(int)entry.value;
                if(entry.key==18)thread=entry.child();
            }
            if(threadKey!=tid || thread==null)continue;
            int n=0;
            while(thread.next() && n<32) {
                if(thread.key==34)text.append('#').append(n++).append(' ').append(frame(thread.child())).append('\n');
            }
            break;
        }
        return text.toString();
    }
}
