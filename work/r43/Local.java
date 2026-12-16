package io.github.ds2port;
import java.io.*;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;
public class Local {
    static int mib;
    static class Rate extends FilterInputStream {
        long got,start;
        Rate(InputStream s){super(s);}
        public int read(byte[] a,int off,int len)throws IOException{
            int n=super.read(a,off,len);
            if(n>0 && mib>0){
                if(got==0)start=System.nanoTime();
                got+=n;
                long delay=start+(long)(got*1e9/(1048576*mib))-System.nanoTime();
                if(got>65536&&delay>0)java.util.concurrent.locks.LockSupport.parkNanos(delay);
            }return n;
        }
    }
    public static void main(String[] args)throws Exception{
        File dir=new File(args[0]);mib=Integer.parseInt(args[1]);
        boolean patch=args[2].equals("patch");
        WifiImportServer s=new WifiImportServer(new File(dir,patch?"Addons":"DS2"),patch?new File(dir,"DS2"):null,0,14L<<30,new String(Files.readAllBytes(Paths.get("wifi.html")),StandardCharsets.UTF_8),x->{});
        s.start();
        try{
            System.out.println(s.url());
            BufferedReader r=new BufferedReader(new InputStreamReader(System.in));
            for(String cmd;(cmd=r.readLine())!=null;){
                if(cmd.equals("clear")){s.clearProgress();System.out.println("cleared");}
                if(cmd.equals("exit"))break;
            }
        }finally{s.stop();}
    }
}