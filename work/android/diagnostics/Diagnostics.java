package io.github.ds2port;

import android.app.Activity;
import android.app.ActivityManager;
import android.app.AlertDialog;
import android.app.ApplicationExitInfo;
import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.database.Cursor;
import android.net.Uri;
import android.os.Build;
import android.os.Environment;
import android.os.Process;
import android.provider.MediaStore;
import android.util.Log;
import android.widget.Button;
import android.widget.Toast;

import java.io.*;
import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;
import java.util.concurrent.Executor;

final class Diagnostics {
    static final int CREATE=4512;
    private static final String TAG="DS2Report";
    private static String version(Context c) {
        try {android.content.pm.PackageInfo p=c.getPackageManager().getPackageInfo(c.getPackageName(),0);
            return p.versionName+" ("+p.getLongVersionCode()+")";
        }catch(Exception ignored){return "unknown";}
    }
    private static String profile(Context c){
        SharedPreferences p=c.getSharedPreferences("ds2.launcher.34",Context.MODE_PRIVATE);
        StringBuilder s=new StringBuilder("stored");
        for(String k:new String[]{"resolution","fps","supersample","fxaa","sharpen","fontScale","vsync","mode","autoRefresh"}) {
            Object v=p.getAll().get(k);
            if(v instanceof Number || v instanceof Boolean)s.append(' ').append(k).append('=').append(v);
        }
        return s.append('\n').toString();
    }
    static void prepare(Context c,File data,File game,File overlay,boolean severed) {
        try {
            String stamp="launch="+version(c)+" pid="+Process.myPid()+" startMs="+System.currentTimeMillis()
                    +" source="+("DS2".equals(game.getName())?"DS2":"game")+" overlay="+(overlay!=null)
                    +" severed="+severed+"\n";
            for(String n:new String[]{"DS2DAT0.DAT","DS2DAT2.DAT","DS2DAT3.DAT"}) {
                File f=overlay==null?null:new File(overlay,n);
                if(f==null || !f.isFile())f=new File(game,n);
                stamp+=n+" bytes="+(f.isFile()?f.length():-1)+"\n";
            }
            new GameJournal(data,c.getFilesDir()).beforeStart(stamp+profile(c));
        }catch(Exception e){Log.w(TAG,"Could not preserve previous run",e);}
    }
    private static final class History {
        static String reason(int i) {
            switch(i) {
                case ApplicationExitInfo.REASON_EXIT_SELF:return "EXIT_SELF";
                case ApplicationExitInfo.REASON_SIGNALED:return "SIGNALED";
                case ApplicationExitInfo.REASON_LOW_MEMORY:return "LOW_MEMORY";
                case ApplicationExitInfo.REASON_CRASH:return "JAVA_CRASH";
                case ApplicationExitInfo.REASON_CRASH_NATIVE:return "NATIVE_CRASH";
                case ApplicationExitInfo.REASON_ANR:return "ANR";
                case ApplicationExitInfo.REASON_USER_REQUESTED:return "USER_REQUESTED";
                case ApplicationExitInfo.REASON_EXCESSIVE_RESOURCE_USAGE:return "RESOURCE_USAGE";
                case ApplicationExitInfo.REASON_PACKAGE_UPDATED:return "PACKAGE_UPDATED";
                default:return "OTHER";
            }
        }
        static void collect(Context c,java.util.List<ReportChoices.Exit> records) {
            int traces=0;
            ActivityManager am=(ActivityManager)c.getSystemService(Context.ACTIVITY_SERVICE);
            for(ApplicationExitInfo x:am.getHistoricalProcessExitReasons(c.getPackageName(),0,16)) {
                if(!c.getPackageName().equals(x.getProcessName()))continue;
                StringBuilder out=new StringBuilder();
                out.append("exitMs=").append(x.getTimestamp()).append(" pid=").append(x.getPid())
                   .append(" reason=").append(reason(x.getReason())).append('(').append(x.getReason())
                   .append(") status=").append(x.getStatus()).append(" pssKiB=").append(x.getPss())
                   .append(" rssKiB=").append(x.getRss()).append('\n');
                if(x.getReason()==ApplicationExitInfo.REASON_CRASH_NATIVE && Build.VERSION.SDK_INT>=31 && traces++<3)
                try(InputStream in=x.getTraceInputStream()) {
                    out.append(TraceFrames.summary(in,x.getPid()));
                } catch(Exception ex){out.append("trace=unavailable ").append(ex.getClass().getSimpleName()).append('\n');}
                String why=reason(x.getReason());
                boolean abnormal=why.endsWith("_CRASH") || "SIGNALED".equals(why) || "ANR".equals(why)
                        || "LOW_MEMORY".equals(why) || "RESOURCE_USAGE".equals(why)
                        || ("EXIT_SELF".equals(why)&&x.getStatus()!=0);
                records.add(new ReportChoices.Exit(x.getTimestamp(),x.getPid(),abnormal,out.toString()));
            }
        }
    }
    private static String summary(Context c,ReportChoices.Choice choice,String status) {
        StringBuilder out=new StringBuilder("DS2 Android local diagnostics v2\n");
        out.append("exporter=").append(version(c)).append(" exportMs=").append(System.currentTimeMillis())
           .append("\nmodel=").append(Build.MANUFACTURER).append(' ').append(Build.MODEL)
           .append(" sdk=").append(Build.VERSION.SDK_INT).append('\n');
        out.append("单次导出只包含所选日志与对应退出记录。nearby-time-only 仅时间相近，不能确定属于同次运行。\n")
           .append("全部导出时，previous 和 older-* 为此前运行，last-fault 为另存的异常。系统记录可能已失效。\n")
           .append("导出版本可能不同于故障版本。大日志只留首尾，已过滤网络等行。空记录不代表正常退出。时间为 Unix 毫秒。\n");
        out.append(status).append(choice.history());
        return out.toString();
    }
    private static String name(){
        return "DS2-log-"+new SimpleDateFormat("yyyyMMdd-HHmmss-SSS",Locale.US).format(new Date())+".zip";
    }
    private static String write(Context c,Uri target,ReportChoices.Choice choice,String status) throws IOException {
        ContentResolver r=c.getContentResolver();
        boolean download=target==null;
        String file=name();
        if(download) {
            ContentValues v=new ContentValues();
            v.put(MediaStore.MediaColumns.DISPLAY_NAME,file);
            v.put(MediaStore.MediaColumns.MIME_TYPE,"application/zip");
            v.put(MediaStore.MediaColumns.RELATIVE_PATH,Environment.DIRECTORY_DOWNLOADS+"/");
            v.put(MediaStore.MediaColumns.IS_PENDING,1);
            target=r.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI,v);
        }
        if(target==null || !"content".equals(target.getScheme()))throw new IOException("No writable target");
        boolean ok=false;
        try {
            String report=summary(c,choice,status);
            try(OutputStream out=r.openOutputStream(target,"w")) {
                if(out==null)throw new IOException("No output stream");
                GameJournal.export(out,report,choice.runs);
            }
            if(download) {
                ContentValues ready=new ContentValues();
                ready.put(MediaStore.MediaColumns.IS_PENDING,0);
                if(r.update(target,ready,null,null)!=1)throw new IOException("Publish failed");
            }
            ok=true;
        } finally {
            // Only clean up the unpublished row just inserted by this export.
            if(download && !ok)try{r.delete(target,null,null);}catch(RuntimeException ignored){}
        }
        try(Cursor result=r.query(target,new String[]{MediaStore.MediaColumns.DISPLAY_NAME},null,null,null)) {
            if(result!=null && result.moveToFirst())file=result.getString(0);
        }catch(RuntimeException ignored){if(!download)file="ZIP";}
        return download?"下载（Download）/"+file:"所选位置 · "+file;
    }

    private ReportChoices.Choice pending;
    private static final class Options {
        final java.util.List<ReportChoices.Exit> exits=new java.util.ArrayList<>();
        String status="";
        Options(Context c) {
            if(Build.VERSION.SDK_INT<30)status="exitHistory=not-supported\n";
            else try {History.collect(c,exits);}
            catch(Exception ex) {status="exitHistory=unavailable "+ex.getClass().getSimpleName()+"\n";}
        }
    }
    private String pendingStatus;
    void ask(Activity a,Button button,Executor worker) {
        if(!button.isEnabled())return;
        button.setEnabled(false);
        button.setText("正在整理日志…");
        worker.execute(()->{
            java.util.List<ReportChoices.Choice> catalog=null;
            String status="";
            try {
                GameJournal journal=new GameJournal(a.getExternalFilesDir(null),a.getFilesDir());
                Options system=new Options(a);
                status=system.status;
                catalog=ReportChoices.list(journal.snapshot(),system.exits);
            } catch(Exception e){Log.w(TAG,"Cannot list diagnostics",e);}
            final java.util.List<ReportChoices.Choice> list=catalog;
            final String note=status;
            a.runOnUiThread(()->{
                if(a.isFinishing()||a.isDestroyed())return;
                button.setEnabled(true);button.setText("导出闪退日志");
                if(list==null) {Toast.makeText(a,"读取日志失败，原文件未改动",Toast.LENGTH_LONG).show();return;}
                choose(a,button,worker,list,note);
            });
        });
    }
    private void choose(Activity a,Button button,Executor worker,java.util.List<ReportChoices.Choice> list,String status) {
        int dp=Math.max(1,Math.round(a.getResources().getDisplayMetrics().density));
        android.widget.ScrollView scroll=new android.widget.ScrollView(a);
        android.widget.RadioGroup group=new android.widget.RadioGroup(a);
        group.setOrientation(android.widget.RadioGroup.VERTICAL);
        group.setPadding(18*dp,6*dp,18*dp,8*dp);
        scroll.addView(group);
        android.widget.TextView hint=new android.widget.TextView(a);
        hint.setText("按手机本地时间选择。仅导出所选记录，含机型、版本、部分设置和游戏路径。不会自动发送。");
        hint.setTextSize(14);hint.setPadding(4*dp,0,4*dp,6*dp);
        group.addView(hint);
        for(int i=0;i<list.size();i++) {
            ReportChoices.Choice entry=list.get(i);
            android.widget.RadioButton radio=new android.widget.RadioButton(a);
            radio.setId(i+1);radio.setSingleLine(false);radio.setTextSize(15);
            radio.setMinHeight(56*dp);
            radio.setText(entry.title+"\n"+entry.detail);
            group.addView(radio,new android.widget.RadioGroup.LayoutParams(-1,-2));
        }
        group.check(1);
        new AlertDialog.Builder(a).setTitle("选择闪退日志").setView(scroll)
            .setPositiveButton("保存到下载",(d,w)->save(a,button,worker,null,list.get(group.getCheckedRadioButtonId()-1),status))
            .setNeutralButton("另存为…",(d,w)->{
                pending=list.get(group.getCheckedRadioButtonId()-1);
                pendingStatus=status;
                try {
                    a.startActivityForResult(new Intent(Intent.ACTION_CREATE_DOCUMENT)
                        .addCategory(Intent.CATEGORY_OPENABLE).setType("application/zip")
                        .putExtra(Intent.EXTRA_TITLE,name()),CREATE);
                }catch(RuntimeException e){pending=null;Toast.makeText(a,"文件选择器不可用，请用「保存到下载」",Toast.LENGTH_LONG).show();}
            }).setNegativeButton("取消",null).show();
    }
    void finishPicker(Activity a,Button button,Executor worker,Uri target) {
        ReportChoices.Choice choice=pending;
        pending=null;
        if(target==null)return;
        // Never silently broaden the export if Android recreated the launcher.
        if(choice==null) {Toast.makeText(a,"选择已过期，请重新选择日志",Toast.LENGTH_LONG).show();return;}
        save(a,button,worker,target,choice,pendingStatus);
    }
    private static void save(Activity a,Button button,Executor worker,Uri target,ReportChoices.Choice choice,String status) {
        if(!button.isEnabled())return;
        button.setEnabled(false);button.setText("正在打包日志…");
        worker.execute(()->{
            String result;
            try {result="已保存到"+write(a,target,choice,status)+"\n\n"+choice.title+"\n请在文件管理器中搜索 DS2-log，核对后再私下发送。";}
            catch(Exception e){Log.w(TAG,"Export failed",e);result="保存失败，请检查剩余空间，或选择另一个保存位置。原日志未清除。";}
            final String message=result;
            a.runOnUiThread(()->{
                if(a.isFinishing()||a.isDestroyed())return;
                button.setText("导出闪退日志");button.setEnabled(true);
                new AlertDialog.Builder(a).setTitle("闪退日志").setMessage(message)
                    .setPositiveButton("知道了",null).show();
            });
        });
    }
}
