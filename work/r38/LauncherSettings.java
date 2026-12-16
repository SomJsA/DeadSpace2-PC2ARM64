package io.github.ds2port;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.Dialog;
import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.widget.*;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;

/** The same schema drives the quick page, complete list, patch page and native launch snapshot. */
final class LauncherSettings {
    private static final int BG=0xff09151c, TILE=0xff122732, EDGE=0xff25424e,
        TEXT=0xffedf6f9, MUTED=0xffabc2cc, ACCENT=0xff70e1e6;
    private static final int MATCH=-1,WRAP=-2;
    private final Activity app;
    private final SharedPreferences store;
    private final JSONObject spec;
    private final ArrayList<Field> items=new ArrayList<>();
    private final TextView summary;
    private static String asset(Context app,String file) {
        try(InputStream in=app.getAssets().open(file);ByteArrayOutputStream bytes=new ByteArrayOutputStream()){
            byte[] buf=new byte[8192];int n;
            while((n=in.read(buf))>0)bytes.write(buf,0,n);
            return bytes.toString(StandardCharsets.UTF_8.name());
        }catch(Exception ex){throw new IllegalStateException(file,ex);}
    }
    static final class Field {
        final String id,title,note,section;
        final int[] values;
        final String[] labels;
        final boolean quick,patch;
        final int initial;
        int index;
        Field(JSONObject o,SharedPreferences prefs) throws Exception {
            id=o.getString("id"); title=o.getString("title");note=o.getString("note");section=o.getString("section");
            quick=o.getBoolean("quick");patch=o.getBoolean("marker");
            JSONArray a=o.getJSONArray("values"),b=o.getJSONArray("labels");
            values=new int[a.length()];labels=new String[a.length()];int d=-1;
            for(int i=0;i<values.length;i++){
                labels[i]=b.getString(i);values[i]=a.getInt(i);
                if(values[i]==o.getInt("default"))d=i;
            }
            if(d<0)throw new IllegalArgumentException(id);
            initial=d;read(prefs);
        }
        void read(SharedPreferences p){
            index=initial;
            Object saved=p.getAll().get(id);
            for(int j=0;j<values.length;j++)if(Integer.valueOf(values[j]).equals(saved))index=j;
        }
        int value(){return values[index];}
        String label(){return labels[index];}
    }
    LauncherSettings(Activity app){
        this.app=app;store=app.getSharedPreferences("ds2.launcher.34",Context.MODE_PRIVATE);
        try{
            spec=new JSONObject(asset(app,"ds2-settings.json"));
            JSONArray rows=spec.getJSONArray("items");
            for(int i=0;i<rows.length();i++)items.add(new Field(rows.getJSONObject(i),store));
        }catch(Exception e){throw new IllegalStateException("启动器设置损坏",e);}
        summary=text("",13,ACCENT,false);refresh();
    }
    int value(String key){for(Field f:items)if(key.equals(f.id))return f.value();throw new IllegalArgumentException(key);}
    int[] snapshot(int cap){
        int[] v=new int[items.size()];
        for(int i=0;i<v.length;i++)v[i]="fps".equals(items.get(i).id)?cap:items.get(i).value();
        return v;
    }
    void patch(ContentPacks p){
        p.anisotropy=value("af");p.invertABXY=value("abxy")==1;
        p.skipIntro=value("skip")==1;p.fixInputHistory=value("history")==1;
    }
    static void safeArea(Window win,View view){
        if(android.os.Build.VERSION.SDK_INT<30){view.setFitsSystemWindows(true);return;}
        win.setDecorFitsSystemWindows(false);
        view.setOnApplyWindowInsetsListener((v,wi)->{
            android.graphics.Insets inset=wi.getInsets(android.view.WindowInsets.Type.systemBars()|android.view.WindowInsets.Type.displayCutout());
            v.setPadding(inset.left,inset.top,inset.right,inset.bottom);
            return android.view.WindowInsets.CONSUMED;
        });
        view.requestApplyInsets();
    }
    private int dp(int n){return Math.round(n*app.getResources().getDisplayMetrics().density);}
    private LinearLayout box(boolean row){
        LinearLayout b=new LinearLayout(app);b.setOrientation(row?LinearLayout.HORIZONTAL:LinearLayout.VERTICAL);
        if(row)b.setGravity(Gravity.CENTER_VERTICAL);return b;
    }
    private TextView text(String s,float size,int color,boolean bold){
        TextView t=new TextView(app);t.setText(s);t.setTextColor(color);t.setTextSize(size);
        if(bold)t.setTypeface(Typeface.DEFAULT_BOLD);
        t.setIncludeFontPadding(false);t.setLineSpacing(dp(2),1);return t;
    }
    private GradientDrawable tile(int fill,int edge){
        GradientDrawable d=new GradientDrawable();d.setColor(fill);d.setCornerRadius(dp(11));
        d.setStroke(dp(1),edge);return d;
    }
    private void line(LinearLayout b,View v,int gap){
        LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(MATCH,WRAP);
        p.topMargin=dp(gap);b.addView(v,p);
    }
    private void flex(LinearLayout b,View v,float weight,int gap){
        LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(0,WRAP,weight);
        p.leftMargin=dp(gap);b.addView(v,p);
    }
    private Button button(String title,Runnable action,boolean hot){
        Button b=new Button(app);b.setAllCaps(false);b.setText(title);b.setTextSize(14);
        b.setTypeface(Typeface.DEFAULT_BOLD);b.setTextColor(hot?BG:ACCENT);
        b.setMinWidth(0);b.setMinimumWidth(0);b.setMinHeight(dp(46));b.setMinimumHeight(dp(46));
        b.setPadding(dp(6),dp(9),dp(6),dp(9));b.setBackground(tile(hot?ACCENT:TILE,hot?ACCENT:EDGE));
        b.setOnClickListener(v->action.run());return b;
    }
    private void refresh(){
        StringBuilder s=new StringBuilder();
        for(Field f:items)if(f.quick){if(s.length()>0)s.append("  ·  ");s.append(f.label());}
        if(value("supersample")>100)for(Field f:items)if(f.id.equals("supersample"))s.append("  ·  超采样 ").append(f.label());
        if(value("sharpen")>0)for(Field f:items)if(f.id.equals("sharpen"))s.append("  ·  ").append(f.label()).append("锐化");
        summary.setText(s);
    }
    void addTo(LinearLayout root,Runnable updated){
        LinearLayout row=box(true);
        flex(row,button("游戏设置",()->new Panel(0,updated).show(),false),1,0);
        flex(row,button("Marker Patch",()->new Panel(1,updated).show(),false),1.4f,6);
        flex(row,button("关于",()->new Panel(2,updated).show(),false),.72f,6);
        line(root,row,11);summary.setPadding(dp(2),dp(2),dp(2),dp(10));line(root,summary,10);
    }
    final class Panel extends Dialog {
        int page;
        final Runnable updated;
        LinearLayout body;
        Panel(int mode,Runnable cb){super(app,android.R.style.Theme_Material_NoActionBar);page=mode;updated=cb;}
        @Override public void onCreate(Bundle state){
            super.onCreate(state);
            for(Field f:items)f.read(store);
            Window w=getWindow();w.setStatusBarColor(BG);w.setNavigationBarColor(BG);w.setBackgroundDrawableResource(android.R.color.transparent);
            build();
        }
        @Override public void onBackPressed(){
            if(page==3||page==4){page=page==3?0:2;build();}else dismiss();
        }
        @Override public void dismiss(){for(Field f:items)f.read(store);super.dismiss();}
        void done(){
            SharedPreferences.Editor edit=store.edit();
            for(Field f:items)edit.putInt(f.id,f.value());
            if(!edit.commit()){Toast.makeText(app,"保存失败，请检查空间",Toast.LENGTH_LONG).show();return;}
            refresh();dismiss();updated.run();
        }
        void title(String line){TextView t=text(line,14,ACCENT,true);t.setPadding(dp(2),dp(10),0,0);line(body,t,9);}
        void paragraph(String s){
            TextView t=text(s,14,MUTED,false);t.setPadding(dp(3),dp(2),dp(3),dp(2));line(body,t,8);
        }
        void logo(){
            try(InputStream in=app.getAssets().open("MarkerPatch_Logo.png")){
                ImageView v=new ImageView(app);v.setImageBitmap(android.graphics.BitmapFactory.decodeStream(in));
                v.setScaleType(ImageView.ScaleType.FIT_CENTER);v.setContentDescription("Marker Patch");
                body.addView(v,new LinearLayout.LayoutParams(MATCH,dp(112)));
            }catch(java.io.IOException e){throw new IllegalStateException(e);}
        }
        void field(Field f){
            LinearLayout row=box(true),copy=box(false);row.setMinimumHeight(dp(56));
            row.setBackground(tile(TILE,EDGE));row.setPadding(dp(15),dp(12),dp(14),dp(12));
            line(copy,text(f.title,16,TEXT,true),0);
            if(!f.note.isEmpty())line(copy,text(f.note,12,MUTED,false),5);
            flex(row,copy,1,0);
            row.setContentDescription(f.title+"　"+f.label());
            if(f.labels.length==2 && "关".equals(f.labels[0]) && "开".equals(f.labels[1])){
                android.widget.Switch toggle=new android.widget.Switch(app);
                toggle.setThumbTintList(android.content.res.ColorStateList.valueOf(ACCENT));
                toggle.setChecked(f.index==1);toggle.setClickable(false);toggle.setFocusable(false);
                toggle.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);row.addView(toggle);
                row.setOnClickListener(v->{f.index=1-f.index;toggle.setChecked(f.index==1);row.setContentDescription(f.title+"　"+f.label());});
            }else{
                TextView current=text(f.label()+"  ›",14,ACCENT,true);current.setGravity(Gravity.END);
                current.setPadding(dp(12),0,0,0);row.addView(current);
                row.setOnClickListener(v->new AlertDialog.Builder(app,android.R.style.Theme_Material_Dialog_Alert)
                    .setTitle(f.title).setSingleChoiceItems(f.labels,f.index,(d,k)->{
                        f.index=k;current.setText(f.label()+"  ›");row.setContentDescription(f.title+"　"+f.label());d.dismiss();
                    }).setNegativeButton("取消",null).show());
            }
            row.setFocusable(true);line(body,row,7);
        }
        void build(){
            LinearLayout wrap=box(false),top=box(true);
            wrap.setBackgroundColor(BG);
            int x=dp(15);top.setPadding(x,dp(10),x,dp(7));top.setBackgroundColor(0xff0b1b24);
            Button back=button(page>=3?"返回":page==2?"关闭":"取消",this::onBackPressed,false);
            top.addView(back,new LinearLayout.LayoutParams(dp(62),WRAP));
            TextView title=text(new String[]{"游戏设置","Marker Patch","关于","全部设置项","许可文本"}[page],18,TEXT,true);
            title.setGravity(Gravity.CENTER);flex(top,title,1,0);
            top.addView((page==2||page==4)?new View(app):button("保存",this::done,true),new LinearLayout.LayoutParams(dp(62),(page==2||page==4)?dp(1):WRAP));
            wrap.addView(top);ScrollView scroll=new ScrollView(app);
            wrap.addView(scroll,new LinearLayout.LayoutParams(MATCH,0,1));
            body=box(false);body.setPadding(x,dp(11),x,dp(30));scroll.addView(body);
            if(page==1||page==2){
                logo();
                if(page==2)title("Android   /   ARM64   ·   0.2.16");
                else title("集成与依赖");
                paragraph(spec.optString("patch"));paragraph(spec.optString("intro"));paragraph(spec.optString("android"));
            }
            if(page==4){
                TextView t=text(asset(app,"Notices.txt"),12,MUTED,false);t.setTextIsSelectable(true);line(body,t,0);
            }else if(page==2){
                title("软件依赖与致谢");
                JSONArray parts=spec.optJSONArray("parts");
                for(int i=0;i<parts.length();i++)paragraph(parts.optString(i));
                line(body,button("查看许可文本",()->{page=4;build();},false),17);
            }else{
                if(page==0){
                    title("常用设置");for(Field f:items)if(f.quick)field(f);
                    line(body,button("全部设置项  ›",()->{page=3;build();},false),16);
                }else{
                    JSONArray groups=spec.optJSONArray("groups");
                    for(int i=0;i<groups.length();i++){
                        String name=groups.optString(i);boolean started=false;
                        for(Field f:items)if(f.section.equals(name)&&(page!=1||f.patch)){
                            if(!started){title(name);started=true;}field(f);
                        }
                    }
                    line(body,button(page==1?"恢复补丁默认值":"恢复全部默认值",()->{
                        for(Field f:items)if(page!=1||f.patch)f.index=f.initial;
                        build();
                    },false),18);
                }
                paragraph("保存后在下次启动游戏时应用。游戏内设置不会保存到启动器。");
            }
            setContentView(wrap);safeArea(getWindow(),wrap);
        }
    }
}