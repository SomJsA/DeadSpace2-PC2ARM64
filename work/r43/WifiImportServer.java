package io.github.ds2port;

import android.util.Log;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.locks.ReentrantLock;

public final class WifiImportServer {
    public interface Listener { void onComplete(String message); }
    private static final String TAG="DS2PortWifi";
    // Two launcher instances cannot race during activity teardown.
    private static final ReentrantLock WRITER=new ReentrantLock();
    private final ThreadPoolExecutor io=new ThreadPoolExecutor(4,4,10L,TimeUnit.SECONDS,
        new ArrayBlockingQueue<Runnable>(6),r->{Thread t=new Thread(r,"DS2-import");t.setDaemon(true);return t;});
    private final Set<Socket> clients=Collections.newSetFromMap(new ConcurrentHashMap<Socket,Boolean>());
    private final File root,base;
    private final int port;
    private final long maxBytes;
    private final Listener listener;
    private final String token;
    private final byte[] page;
    private ServerSocket server;
    private String address;
    private volatile boolean running;
    private volatile String info="等待电脑选择目录";
    private volatile long lastActivity;
    private volatile boolean transferring;
    private long sampled,sampledBytes,lastUI;
    private double speed;
    private ResumeImport transfer;
    private String finishedId="",finishedMessage="";
    public WifiImportServer(File root,File base,int port,long limit,String html,Listener listener){
        this.root=root;this.base=base;this.port=port;maxBytes=limit;this.listener=listener;
        byte[] random=new byte[16];new SecureRandom().nextBytes(random);
        StringBuilder b=new StringBuilder();
        for(byte x:random)b.append(Integer.toHexString((x&255)+256).substring(1));
        token=b.toString();
        page=html.replace("__PATCH__",base!=null?"true":"false").getBytes(StandardCharsets.UTF_8);
    }
    public void start()throws IOException{
        for(int i=0;i<12;i++){
            ServerSocket tmp=new ServerSocket();
            try{
                tmp.setReuseAddress(true);
                tmp.bind(new InetSocketAddress(port+i),12);
                server=tmp;break;
            }catch(IOException ex){try{tmp.close();}catch(IOException ignored){}if(i==11)throw ex;}
        }
        address="http://"+localIpv4()+":"+server.getLocalPort()+"/"+token+"/";
        running=true;
        if(hasProgress())note("有未完成的导入。选回原目录可续传");
        Thread accept=new Thread(this::loop,"DS2-listener");accept.setDaemon(true);accept.start();
    }
    public String url(){return address;}
    public boolean hasProgress(){return ResumeImport.exists(root,base!=null);}
    public void stop(){
        running=false;
        if(server!=null)try{server.close();}catch(IOException ignored){}
        for(Socket s:clients)close(s);
        io.shutdownNow();
    }
    private static void close(Socket s){try{s.close();}catch(IOException ignored){}}
    private void loop(){
        while(running){
            try{
                Socket socket=server.accept();
                clients.add(socket);
                try{
                    if(!running)throw new RejectedExecutionException();
                    io.execute(()->{
                        try{if(running)handle(socket);}
                        catch(IOException ignored){}
                        catch(RuntimeException ex){Log.w(TAG,"import worker",ex);}
                        finally{clients.remove(socket);close(socket);}
                    });
                }catch(RejectedExecutionException ex){clients.remove(socket);close(socket);}
            }catch(IOException e){if(running)Log.w(TAG,"accept failed",e);}
        }
    }
    // Replaced by the unmodified network interface selector from the previous launcher.
    /*IP_SELECTOR*/

    static long now(){return System.nanoTime()/1000000;}
    private void note(String msg){transferring=false;info=msg;}
    public String status(){
        long idle=now()-lastActivity;
        String s=info;
        if(transferring&&idle>8500)s+="\n已 "+idle/1000+" 秒没有新数据，可用原目录继续";
        return s;
    }
    private void report(String step,String path,int n,int count,long pos,long size,long total,long goal)throws IOException{
        if(!running||Thread.currentThread().isInterrupted())throw new IOException("已暂停，进度保留");
        long t=now();
        if(!transferring||t-lastActivity>4500||total<sampledBytes){
            sampled=t;sampledBytes=total;speed=0;lastUI=0;
        }
        transferring=true;lastActivity=t;
        // A pause can outlast the UI throttle. Always publish a verified boundary.
        if(t-lastUI<300 && total!=goal && !"已校验".equals(step))return;
        lastUI=t;
        if(t-sampled>=500){
            double rate=(total-sampledBytes)*1000.0/(t-sampled);
            speed=speed<=0?rate:speed*.5+rate*.5;
            sampledBytes=total;sampled=t;
        }
        String clock="";
        if(speed>0){
            long left=(long)Math.ceil((goal-total)/speed);
            clock=String.format(Locale.ROOT,"  %.1f MB/s  约 %d分%02d秒",speed/1e6,left/60,left%60);
        }
        info=String.format(Locale.ROOT,"%s %d/%d  %s  %.1f%%\n总计 %.1f%%  %.1f / %.1f MB%s",
            step,n,count,path,100.0*pos/size,100.0*total/goal,total/1e6,goal/1e6,clock);
    }
    public void clearProgress()throws IOException{
        if(!WRITER.tryLock())throw new IOException("正在收发。先暂停电脑端，再清除断点");
        try{
            if(!running)throw new IOException("服务已停止");
            if(transferring && now()-lastActivity<1800)throw new IOException("先暂停上传，稍后再清除断点");
            transfer=null;ResumeImport.clear(root,base!=null);
            note("本模式的未完成进度已清除");
        }finally{WRITER.unlock();}
    }
    private static String line(InputStream in)throws IOException{
        StringBuilder b=new StringBuilder();
        while(true){
            int c=in.read();
            if(c<0)throw new EOFException();
            if(c=='\n')return b.toString();
            if(c!='\r')b.append((char)c);
            if(b.length()>4096)throw new IOException("header too long");
        }
    }
    private static void reply(OutputStream out,int code,String type,byte[] data,boolean keep)throws IOException{
        String headers="HTTP/1.1 "+code+(code==200?" OK":" Error")+"\r\nContent-Type: "+type+"; charset=utf-8\r\n"+
          "Content-Length: "+data.length+"\r\nConnection: "+(keep?"keep-alive":"close")+
          "\r\nCache-Control: no-store\r\nX-Content-Type-Options: nosniff\r\nReferrer-Policy: no-referrer\r\n"+
          "Content-Security-Policy: default-src 'none'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'\r\n\r\n";
        out.write(headers.getBytes(StandardCharsets.US_ASCII));out.write(data);out.flush();
    }
    private static void text(OutputStream out,int code,String body,boolean keep)throws IOException{
        reply(out,code,"text/plain",body.getBytes(StandardCharsets.UTF_8),keep);
    }
    private void handle(Socket socket)throws IOException{
        socket.setTcpNoDelay(true);
        DataInputStream in=new DataInputStream(new BufferedInputStream(socket.getInputStream(),65536));
        OutputStream out=new BufferedOutputStream(socket.getOutputStream(),8192);
        for(int req=0;req<256&&running;req++){
            socket.setSoTimeout(req==0?4000:12500);
            String[] r=line(in).split(" ");
            if(r.length!=3||!r[1].startsWith("/"+token+"/")){text(out,403,"请打开手机最新显示的完整地址",false);return;}
            long length=-1;
            boolean keep=r[2].equals("HTTP/1.1")&&req<255;
            int headerBytes=0;
            while(true){
                String h=line(in);if(h.length()==0)break;
                if((headerBytes+=h.length())>32768)throw new IOException("headers too large");
                int i=h.indexOf(':');if(i<=0)throw new IOException("invalid HTTP");
                String key=h.substring(0,i).toLowerCase(Locale.ROOT),v=h.substring(i+1).trim();
                if(key.equals("content-length")){
                    if(length>=0)throw new IOException("duplicate length");
                    length=ResumeImport.integer(v);
                }else if(key.equals("transfer-encoding")){text(out,400,"需要明确的文件长度",false);return;}
                else if(key.equals("connection")&&v.equalsIgnoreCase("close"))keep=false;
            }
            String path=r[1].substring(token.length()+2);
            if(r[0].equals("GET")&&length<=0){
                if(path.isEmpty())reply(out,200,"text/html",page,keep);
                else if(path.equals("status"))text(out,200,status(),keep);
                else {text(out,404,"请打开完整地址",false);return;}
                if(!keep)return;
                continue;
            }
            if(!WRITER.tryLock()){text(out,423,"手机正在处理上个请求，稍后重试",false);return;}
            String result;
            try{
                if(!running)return;
                socket.setSoTimeout(30000);
                result=action(r[0],path,length,in);
            }catch(IOException ex){
                String message=ex.getMessage()==null?"连接已断开，保留已确认分块":ex.getMessage();
                boolean retry=ex instanceof EOFException||ex instanceof SocketException||
                    ex instanceof InterruptedIOException||message.startsWith("CRC32");
                note(retry?"连接中断或分块异常，已保留进度":message);
                text(out,ex instanceof ResumeImport.Conflict?409:retry?503:400,message,false);
                return;
            }finally{WRITER.unlock();}
            text(out,200,result,keep);
            if(!keep)return;
        }
    }
    private String action(String method,String path,long length,DataInputStream in)throws IOException{
        if(method.equals("POST")&&path.equals("plan")){
            if(length<=0||length>ResumeImport.MAX_PLAN)throw new IOException("清单长度异常");
            byte[] data=new byte[(int)length];in.readFully(data);
            String id=ResumeImport.digest(data);
            if(!finishedId.isEmpty()){
                if(finishedId.equals(id))return "done\n"+finishedMessage;
                throw new ResumeImport.Conflict("已完成一次导入，请在手机上重新打开服务");
            }
            note("正在核对目录和手机剩余空间");
            if(transfer==null||!id.equals(transfer.id)){
                ResumeImport batch=new ResumeImport(root,base,maxBytes,data,this::report);
                batch.open();transfer=batch;
            }else transfer.open();
            note(String.format(Locale.ROOT,"已核对 %.1f / %.1f MB，等待电脑发送",transfer.done()/1e6,transfer.total/1e6));
            return transfer.reply();
        }
        if(method.equals("POST")&&path.matches("commit\\?sid=[a-f0-9]{64}")&&length<=0){
            String id=path.substring(11);
            if(finishedId.equals(id))return finishedMessage;
            if(transfer==null||!id.equals(transfer.id))throw new ResumeImport.Conflict("请重新核对目录");
            note("传输结束，校验资源索引和影片");
            String ok=transfer.publish();
            finishedId=id;finishedMessage=ok;transfer=null;
            note("导入完成 · "+root.getName()+"\n"+ok+"\n请点「停止 Wi-Fi」");
            listener.onComplete(ok);
            return ok;
        }
        if(method.equals("PUT")&&path.matches("chunk\\?sid=[a-f0-9]{64}&i=[0-9]{1,6}&crc=[0-9]{1,10}(,[0-9]{1,10}){0,7}")){
            String[] args=path.split("&");
            if(transfer==null||!transfer.ready||!args[0].substring(10).equals(transfer.id))
                throw new ResumeImport.Conflict("请重新核对目录");
            int index=Integer.parseInt(args[1].substring(2));
            String[] sums=args[2].substring(4).split(",");
            if(index!=transfer.crc.size()||index+sums.length>transfer.pieces.size())
                throw new ResumeImport.Conflict("断点已变化，请重新连接");
            long bytes=0;
            for(int j=0;j<sums.length;j++){
                ResumeImport.Piece p=transfer.pieces.get(index+j);
                if(p.number!=transfer.pieces.get(index).number||Long.parseLong(sums[j])>0xffffffffL)
                    throw new IOException("分块范围异常");
                bytes+=p.size;
            }
            if(length!=bytes)throw new IOException("分块长度不匹配");
            for(int j=0;j<sums.length;j++){
                transfer.receive(index+j,transfer.pieces.get(index+j).size,Long.parseLong(sums[j]),in);
            }
            return Integer.toString(index+sums.length);
        }
        throw new IOException("导入页面已更新，请重新打开手机显示的网址");
    }
}