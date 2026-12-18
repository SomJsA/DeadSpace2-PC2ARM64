package io.github.ds2port;

import android.app.ActivityManager;
import android.content.Context;
import android.os.Process;
import android.os.SystemClock;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;

/** Bounded, app-private notes for the same session. Never read process lists, user paths or other apps. */
final class RunWatch {
    private final ActivityManager am;
    private final File dir;
    private final String session;
    private String recent="";
    private long next;
    private int samples;
    volatile int trim=-1;
    volatile int temp=-1;
    private boolean stopped;

    RunWatch(Context c,String stamp){
        am=c.getSystemService(ActivityManager.class);
        dir=new File(c.getFilesDir(),"ds2-exits");
        session=stamp;
    }
    private static int rss(){
        try(BufferedReader r=new BufferedReader(new FileReader("/proc/self/status"))){
            String line;
            while((line=r.readLine())!=null)if(line.startsWith("VmRSS:"))
                return Integer.parseInt(line.substring(6).trim().split("\\s+")[0]);
        }catch(Exception ignored){}
        return -1;
    }
    void tick(boolean background){
        long now=SystemClock.elapsedRealtime();
        if(now<next)return;
        next=now+15000;
        try{
            ActivityManager.MemoryInfo m=new ActivityManager.MemoryInfo();
            am.getMemoryInfo(m);
            String line="sampleMs="+System.currentTimeMillis()+" rssKiB="+rss()+" availMiB="+(m.availMem>>20)
                +" thresholdMiB="+(m.threshold>>20)+" low="+(m.lowMemory?1:0)
                +" trim="+trim+" temp_dC="+temp+" background="+(background?1:0)+"\n";
            synchronized(this){
                if(stopped)return;
                if(samples==4)recent=recent.substring(recent.indexOf('\n')+1);
                else samples++;
                recent+=line;
                write("");
            }
        }catch(Exception ignored){}
    }
    private void write(String last)throws IOException{
        File out=new File(dir,"session"),tmp=new File(dir,"session.next");
        byte[] data=(session+recent+last).getBytes(StandardCharsets.UTF_8);
        if(data.length>=4096)return;
        Files.write(tmp.toPath(),data);
        Files.move(tmp.toPath(),out.toPath(),StandardCopyOption.ATOMIC_MOVE,StandardCopyOption.REPLACE_EXISTING);
    }
    synchronized void stop(String why){
        if(stopped)return;
        stopped=true;
        String code=why.startsWith("battery")?"battery_or_heat":
            (why.startsWith("screen")||why.startsWith("locked"))?"screen_or_lock":"background".equals(why)?"background":
            "return_launcher".equals(why)?"return_launcher":
            "game activity destroyed".equals(why)?"destroy":"other";
        try{write("guardMs="+System.currentTimeMillis()+" guard="+code+" temp_dC="+temp+"\n");}
        catch(Exception ignored){}
    }
}
