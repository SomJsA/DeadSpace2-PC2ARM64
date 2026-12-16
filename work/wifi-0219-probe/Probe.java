package io.github.ds2port;
import java.io.*;
import java.net.InetSocketAddress;
import java.util.concurrent.locks.LockSupport;
public class Probe {
    static class Throttle extends FilterInputStream {
        long readBytes; long start;
        Throttle(InputStream s){ super(s); }
        public int read(byte[] b, int off, int n) throws IOException {
            int got = super.read(b,off,n);
            if(got>0){
                if (readBytes==0) start=System.nanoTime();
                readBytes+=got;
                long until=start+readBytes*1000000000L/(4*1024*1024);
                if (readBytes>65536) LockSupport.parkNanos(Math.max(0,until-System.nanoTime()));
            }
            return got;
        }
    }
    public static void main(String[] args)throws Exception{
        WifiImportServer w = new WifiImportServer(new File(args[0],"DS2"),null,0,14L<<30,new WifiImportServer.Listener(){
            public void onState(String t){}
            public void onUploaded(String f,long n){}
            public void onComplete(String s){throw new AssertionError("synthetic input must never publish");}
        });
        w.start();
        try{
            System.out.println(w.url());
            System.out.flush();
            System.in.read();
        } finally {w.stop();}
    }
}