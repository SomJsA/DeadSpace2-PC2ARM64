package io.github.ds2port;

import android.app.*;
import android.content.*;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Bundle;
import android.text.InputFilter;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.text.SimpleDateFormat;
import java.util.*;
import java.util.concurrent.*;
import static io.github.ds2port.SaveManager.*;

/** A launcher-only, local save library. All file I/O runs on one worker. */
public final class SaveScreen extends Activity {
    private static final int OPEN=481, CREATE=482;
    private static final int BG=0xff09151c, CARD=0xff122731, LINE=0xff24404a;
    private static final int WHITE=0xffeef9fc, MUTED=0xffabc4cd, CYAN=0xff73e5eb, AMBER=0xffffc790;
    private final ExecutorService io=Executors.newSingleThreadExecutor();
    private SaveManager store;
    private Lease lease;
    private Slot[] slots;
    private LinearLayout body;
    private TextView status;
    private ScrollView scroll;
    private ProgressBar progress;
    private boolean busy, destroyed;
    private int detail;
    private Slot exporting;
    private boolean portable;

    private int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
    private GradientDrawable shape(int fill,int stroke,int radius){
        GradientDrawable bg=new GradientDrawable();
        bg.setColor(fill);bg.setCornerRadius(dp(radius));bg.setStroke(dp(1),stroke);
        return bg;
    }
    private LinearLayout box(LinearLayout parent,boolean horizontal){
        LinearLayout group=new LinearLayout(this);
        group.setOrientation(horizontal?LinearLayout.HORIZONTAL:LinearLayout.VERTICAL);
        if(horizontal)group.setGravity(Gravity.CENTER_VERTICAL);
        if(parent!=null)parent.addView(group,new LinearLayout.LayoutParams(-1,-2));
        return group;
    }
    private TextView text(LinearLayout parent,String value,int size,int color){
        TextView v=new TextView(this);
        v.setText(value);v.setTextSize(size);v.setTextColor(color);
        v.setPadding(0,dp(3),0,dp(3));v.setLineSpacing(dp(2),1);
        parent.addView(v,new LinearLayout.LayoutParams(-1,-2));
        return v;
    }
    private LinearLayout card(){
        LinearLayout p=box(body,false);
        p.setPadding(dp(15),dp(11),dp(15),dp(12));
        p.setBackground(shape(CARD,LINE,13));
        ((LinearLayout.LayoutParams)p.getLayoutParams()).bottomMargin=dp(12);
        return p;
    }
    private void button(LinearLayout row,String label,boolean primary,Runnable action){
        Button b=new Button(this);
        b.setText(label);b.setAllCaps(false);b.setTextSize(15);
        b.setTypeface(Typeface.DEFAULT_BOLD);
        b.setTextColor(primary?BG:WHITE);b.setMinWidth(0);b.setMinimumWidth(0);
        b.setPadding(dp(5),dp(7),dp(5),dp(7));
        b.setMinHeight(dp(48));b.setBackground(new android.graphics.drawable.RippleDrawable(
            android.content.res.ColorStateList.valueOf(0x448acbd7),shape(primary?CYAN:0xff193440,primary?CYAN:LINE,10),null));
        b.setOnClickListener(v->{if(!busy)action.run();});
        LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(0,-2,1);
        lp.setMargins(0,dp(5),0,dp(5));if(row.getChildCount()>0)lp.leftMargin=dp(8);
        row.addView(b,lp);
    }
    private void info(String s){Toast.makeText(this,s,Toast.LENGTH_LONG).show();}
    private String reason(Throwable e){
        String s=e.getMessage();
        return s==null || s.isEmpty()?"无法访问所选文件，请检查存储空间和文件位置":s;
    }
    private interface Work<T> {T run() throws Exception;}
    private interface Done<T> {void show(T result);}
    private <T> void run(String msg,Work<T> op,Done<T> next){
        if(busy || destroyed)return;
        busy=true;progress.setVisibility(View.VISIBLE);
        CharSequence old=status.getText();status.setText(msg);
        io.execute(()->{
            try {
                T value=op.run();
                runOnUiThread(()->{
                    if(destroyed || isFinishing())return;
                    busy=false;progress.setVisibility(View.INVISIBLE);status.setText(old);
                    next.show(value);
                });
            }catch(Exception ex){
                runOnUiThread(()->{
                    if(destroyed || isFinishing())return;
                    busy=false;progress.setVisibility(View.INVISIBLE);status.setText(old);
                    new AlertDialog.Builder(this).setTitle("操作未完成").setMessage(reason(ex))
                        .setPositiveButton("知道了",(d,w)->{if(lease==null)finish();else refresh(0);})
                        .setCancelable(false).show();
                });
            }
        });
    }
    @Override protected void onCreate(Bundle state){
        super.onCreate(state);
        LinearLayout root=box(null,false);root.setBackgroundColor(BG);
        LinearLayout header=box(root,false);
        header.setPadding(dp(18),dp(10),dp(18),0);
        LinearLayout title=box(header,true);
        TextView back=text(title,"‹  返回",16,CYAN);
        back.setGravity(Gravity.CENTER_VERTICAL);back.setMinHeight(dp(48));
        back.setLayoutParams(new LinearLayout.LayoutParams(dp(80),-2));back.setOnClickListener(v->back());
        text(title,"存档管理",23,WHITE).setTypeface(Typeface.DEFAULT_BOLD);
        status=text(header,"正在读取存档…",14,MUTED);
        progress=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);
        progress.setIndeterminate(true);header.addView(progress,new LinearLayout.LayoutParams(-1,dp(6)));
        scroll=new ScrollView(this);
        body=box(null,false);body.setPadding(dp(18),dp(10),dp(18),dp(24));
        scroll.addView(body,new ScrollView.LayoutParams(-1,-2));
        root.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));
        setContentView(root);LauncherSettings.safeArea(getWindow(),root);
        store=new SaveManager(getExternalFilesDir(null),getFilesDir());
        run("正在核对存档…",()->{lease=new Lease(getFilesDir());return store.scan();},data->{slots=data;list();});
    }
    @Override protected void onDestroy(){
        destroyed=true;io.execute(()->{if(lease!=null)lease.close();});io.shutdown();super.onDestroy();
    }
    private void back(){
        if(busy){info("请等待文件操作完成");return;}
        if(detail!=0)list();else finish();
    }
    @Override public void onBackPressed(){back();}
    private void refresh(int n){
        run("正在读取存档…",store::scan,data->{
            slots=data;
            if(n>0 && slots[n-1].item!=null)show(slots[n-1]);else list();
        });
    }
    private void page(int n,String msg){
        detail=n;status.setText(msg);body.removeAllViews();scroll.scrollTo(0,0);
    }
    private String date(long t){return new SimpleDateFormat("yyyy-MM-dd  HH:mm:ss",Locale.getDefault()).format(new Date(t));}
    private void list(){
        int count=0;
        for(Slot s:slots)if(!s.empty())count++;
        page(0,"已占用 "+count+" / "+SLOTS+"   ·   点选存档查看详情和备注");
        button(box(body,true),"导入存档",true,this::pick);
        text(body,"支持单个 .deadspace2saved 文件或本页导出的带备注 ZIP。导入时可指定槽位。",14,MUTED)
            .setPadding(0,dp(5),0,dp(17));
        if(count==0)text(body,"暂无游戏存档",18,WHITE);
        for(Slot s:slots){
            if(s.empty() && s.previous==null && s.historyWarning.isEmpty())continue;
            LinearLayout group=card();
            if(!s.problem.isEmpty())text(group,s.problem+"。已保留原文件，暂不允许覆盖。",15,AMBER);
            if(!s.historyWarning.isEmpty())text(group,s.historyWarning,14,AMBER);
            if(s.item!=null){
                text(group,"槽位 "+number(s.n)+"    "+s.item.campaign+"     ›",14,CYAN);
                text(group,s.item.title,19,WHITE).setTypeface(Typeface.DEFAULT_BOLD);
                text(group,s.item.time,14,MUTED);
                text(group,date(s.modified),13,MUTED);
                if(!s.note.isEmpty())text(group,s.note,15,CYAN).setMaxLines(2);
                group.setOnClickListener(v->{if(!busy)show(s);});
                group.setFocusable(true);
            }else{
                text(group,"槽位 "+number(s.n),17,WHITE);
                if(s.empty() && s.previous!=null)history(group,s);
            }
        }
    }
    private void show(Slot s){
        Item it=s.item;
        page(s.n,"槽位 "+number(s.n)+"   /   "+it.campaign+(it.cleared?"   ·   通关档":""));
        LinearLayout details=card();
        text(details,it.title,21,WHITE).setTypeface(Typeface.DEFAULT_BOLD);
        text(details,it.time,16,CYAN);
        text(details,"检查点  "+it.checkpoint+"\n文件修改时间  "+date(s.modified),14,MUTED);
        LinearLayout memo=card();
        text(memo,"我的备注",15,CYAN);
        text(memo,s.note.isEmpty()?"还没有备注":s.note,16,s.note.isEmpty()?MUTED:WHITE);
        button(box(memo,true),"编辑备注",false,()->edit(s));
        LinearLayout actions=box(body,true);
        button(actions,"导出原档",true,()->export(s,false));
        button(actions,"导出含备注 ZIP",false,()->export(s,true));
        button(box(body,true),"复制到其他槽位",false,()->choose(new Transfer(it,s.note),true));
        text(body,"复制会保留原槽。备注与这份进度绑定，游戏覆盖存档后，新进度不会沿用旧备注。",14,MUTED);
        if(s.previous!=null)history(body,s);
        text(body,"\n"+name(it.slot)+"\n420288 字节   ·   进度校验通过\nSHA-256\n"+it.hash,13,MUTED).setTextIsSelectable(true);
    }
    private void history(LinearLayout group,Slot s){
        text(group,"\n上份备份   ·   "+s.previous.heading()+"\n"+s.previous.time,14,AMBER);
        button(box(group,true),"恢复上份备份",false,()->confirm(new Transfer(s.previous,null),s,"恢复"));
    }
    private void edit(Slot s){
        EditText note=new EditText(this);
        note.setHint("例如 工作台旁，留两个节点");note.setText(s.note);
        note.setMinLines(2);note.setMaxLines(5);
        note.setFilters(new InputFilter[]{new InputFilter.LengthFilter(NOTE)});note.setSelection(note.length());
        new AlertDialog.Builder(this).setTitle("编辑备注 · "+number(s.n)).setMessage("最多 240 字，清空后保存可移除备注")
            .setView(note).setNegativeButton("取消",null).setPositiveButton("保存备注",(d,w)->{
                String memo=note.getText().toString();
                run("正在保存备注…",()->{store.saveNote(s.item,memo);return store.inspect(s.n);},updated->{
                    slots[s.n-1]=updated;
                    if(updated.item!=null)show(updated);else list();
                    info("备注已保存");
                });
            }).show();
    }

    private void choose(Transfer src,boolean copy){
        ArrayList<Slot> choices=new ArrayList<>();
        ArrayList<String> labels=new ArrayList<>();
        for(Slot s:slots){
            if((copy && s.n==src.item.slot) || !s.problem.isEmpty())continue;
            choices.add(s);
            labels.add(s.summary());
        }
        if(choices.isEmpty()){info("没有可选的目标槽位");return;}
        String title="源 "+number(src.item.slot)+"  ·  "+src.item.heading()+"\n选择目标槽位";
        new AlertDialog.Builder(this).setTitle(title)
            .setItems(labels.toArray(new String[0]),(d,i)->confirm(src,choices.get(i),copy?"复制":"导入"))
            .setNegativeButton("取消",null).show();
    }
    private void confirm(Transfer src,Slot s,String action){
        Item it=src.item;
        boolean replace=s.item!=null;
        String target="槽位 "+number(s.n);
        String msg="来源 "+number(it.slot)+"   "+it.heading()+"\n"+it.time;
        if(src.note!=null && !src.note.isEmpty())msg+="\n备注  "+src.note;
        msg+="\n\n"+(replace?"当前存档   "+s.item.heading()+"\n"+s.item.time+
            "\n\n覆盖前将保留此槽上一份进度。每槽只保留一份，游戏内保存不会创建备份。":"这是一个空槽。");
        new AlertDialog.Builder(this).setTitle(action+"到"+target+(replace?"并覆盖？":"？")).setMessage(msg)
            .setNegativeButton("取消",null).setPositiveButton(replace?"确认覆盖":"确认"+action,(d,w)->
            run("正在写入并校验…",()->{
                store.place(src,s.n,s.revision());
                return store.scan();
            },data->{
                slots=data;
                if(slots[s.n-1].item!=null)show(slots[s.n-1]);else list();
                info(target+" 已"+action);
            })).show();
    }
    private void pick(){
        Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("*/*").addCategory(Intent.CATEGORY_OPENABLE);
        try{startActivityForResult(i,OPEN);}
        catch(ActivityNotFoundException ex){info("未找到系统文件选择器");}
    }
    private void export(Slot s,boolean zip){
        exporting=s;portable=zip;
        Intent i=new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
            .setType(zip?"application/zip":"application/octet-stream")
            .putExtra(Intent.EXTRA_TITLE,zip?"DS2-slot-"+number(s.n)+".zip":name(s.n));
        try{startActivityForResult(i,CREATE);}
        catch(ActivityNotFoundException ex){exporting=null;info("未找到系统文件选择器");}
    }
    @Override protected void onActivityResult(int request,int result,Intent data){
        super.onActivityResult(request,result,data);
        Slot output=exporting;exporting=null;
        if(result!=RESULT_OK || data==null || data.getData()==null)return;
        Uri uri=data.getData();
        if(busy || lease==null){info("页面已重建，请重新选择文件");return;}
        if(!ContentResolver.SCHEME_CONTENT.equals(uri.getScheme())){info("请通过系统文件选择器选择文档");return;}
        if(request==OPEN){
            run("正在校验存档…",()->{
                try(InputStream in=getContentResolver().openInputStream(uri)){return decode(in);}
            },src->choose(src,false));
        }else if(request==CREATE && output!=null){
            boolean zipped=portable;
            run("正在导出…",()->{
                byte[] bytes=zipped?new Transfer(output.item,output.note).pack():output.item.raw();
                try(OutputStream out=getContentResolver().openOutputStream(uri,"wt")){
                    require(out!=null,"无法创建导出文件");
                    out.write(bytes);out.flush();
                }
                return zipped?"存档及备注已导出":"原始存档已导出";
            },this::info);
        }
    }
}
