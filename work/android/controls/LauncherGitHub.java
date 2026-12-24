package io.github.ds2port;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.net.Uri;
import android.widget.Toast;
import java.io.IOException;
import java.net.URL;
import java.util.ArrayList;
import java.util.function.Consumer;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.net.ssl.HttpsURLConnection;
import org.json.JSONArray;
import org.json.JSONObject;

final class LauncherGitHub {
    static final String PROJECT="https://github.com/SomJsA/DeadSpace2-PC2ARM64";
    private static final String RAW="https://raw.githubusercontent.com/SomJsA/DeadSpace2-PC2ARM64/main/";
    private static final Pattern VERSION=Pattern.compile("([0-9]{1,4})\\.([0-9]{1,4})(?:\\.([0-9]{1,4}))?");
    private static final Pattern FILE=Pattern.compile("[a-z0-9][a-z0-9-]{0,62}\\.json");
    private static final Pattern TAG=Pattern.compile("R[0-9]{1,4}(?:\\.[0-9]{1,4}){0,2}");

    private LauncherGitHub(){}

    static void check(Activity app,String current){
        load(app,()->{
            JSONObject release=index().getJSONObject("android");
            String version=release.getString("version");
            String tag=release.getString("tag");
            String asset=release.getString("asset");
            if(!TAG.matcher(tag).matches()||!asset.equals("SomJs-DS2-Android-arm64-"+version+".apk"))
                throw new IOException("invalid release");
            return revision(version)>revision(current)?new String[]{version,tag,
                notes(release),
                release.optString("url", PROJECT+"/releases/tag/"+tag)}:new String[0];
        },release->{
            if(release==null){
                offer(app,t("查看 Android 更新","Check Android releases"),
                    t("如仓库需要登录，请先在浏览器登录 GitHub。下载完整 APK，再由系统安装。","Sign in to GitHub in your browser if needed. Download the full APK and open it with the Android installer."),
                    PROJECT+"/releases","GitHub");
            }else if(release.length==0){
                message(app,t("已是最新版本","You have the latest version"));
            }else{
                offer(app,t("DeadSpace2Port 更新","DeadSpace2Port update")+" "+release[0],
                    (release[2].isEmpty()?t("下载完整 APK，并在 Android 安装器中确认更新。","Download the full APK and confirm the update in the Android installer."):release[2])+"\n\n"+release[3],
                    release[3],t("打开下载页","Open download page"));
            }
        });
    }

    /** Best-effort background check used by the launcher. It never participates in startup. */
    static void automatic(Activity app,String current){
        load(app,()->{
            JSONObject release=index().getJSONObject("android");
            String version=release.getString("version"), tag=release.getString("tag");
            String notes=notes(release);
            String url=release.optString("url",PROJECT+"/releases/tag/"+tag);
            if(!TAG.matcher(tag).matches()||!VERSION.matcher(version).matches())
                throw new IOException("invalid release");
            return revision(version)>revision(current)?new String[]{version,tag,notes,url}:new String[0];
        },release->{
            if(release==null||release.length==0)return;
            android.content.SharedPreferences prefs=app.getSharedPreferences("launcher_updates",0);
            String key=release[1]+"/"+release[0];
            if(prefs.getBoolean("dismissed/"+key,false))return;
            AlertDialog dialog=new AlertDialog.Builder(app)
                .setTitle(t("发现 Android 更新 ","Android update available ")+release[0])
                .setMessage((release[2].isEmpty()?t("GitHub 上有新版本。","A new version is available on GitHub."):release[2])+"\n\n"+release[3])
                .setNegativeButton(t("稍后","Later"),null)
                .setNeutralButton(t("本版本不再提示","Don't remind me for this version"),(d,w)->
                    prefs.edit().putBoolean("dismissed/"+key,true).apply())
                .setPositiveButton(t("打开 Release","Open release"),(d,w)->open(app,release[3])).create();
            dialog.show();
        });
    }

    static void community(Activity app, boolean dv, Consumer<SomLayout> preview, Runnable importFile){
        load(app,()->{
            JSONArray profiles=index().getJSONArray("profiles");
            if(profiles.length()>40)throw new IOException("too many profiles");
            ArrayList<String[]> items=new ArrayList<>();
            for(int i=0;i<profiles.length();i++){
                JSONObject profile=profiles.getJSONObject(i);
                if(!profile.getString("profile").equals(dv?"dv":"somjs"))continue;
                String name=profile.getString("name"), file=profile.getString("file");
                if(!name.isEmpty()&&name.length()<=100&&FILE.matcher(file).matches())
                    items.add(new String[]{name,file});
            }
            return items;
        },items->{
            AlertDialog.Builder dialog=new AlertDialog.Builder(app)
                .setTitle(t("社区按键方案","Community controls"))
                .setNegativeButton(t("取消","Cancel"),null)
                .setNeutralButton(t("导入已下载的 JSON","Import downloaded JSON"),(d,w)->importFile.run());
            if(items==null||items.isEmpty()){
                dialog.setMessage(t("到 GitHub 下载与当前操作方式相同的 JSON，回来导入。私有仓库需要在浏览器登录。","Download a JSON for the current control scheme on GitHub, then return and import it. Sign in in your browser for private repositories."))
                    .setPositiveButton("GitHub",(d,w)->open(app,PROJECT+"/tree/main/community-controls/profiles"));
            }else{
                String[] names=new String[items.size()];
                for(int i=0;i<names.length;i++)names[i]=items.get(i)[0];
                dialog.setItems(names,(d,w)->load(app,
                    ()->SomProfiles.decode(dv,read("community-controls/profiles/"+items.get(w)[1])),
                    result->{
                        if(result==null)message(app,t("方案读取失败","Unable to read this profile"));
                        else preview.accept(result);
                    }));
            }
            dialog.show();
        });
    }

    private static JSONObject index()throws Exception{
        JSONObject index=new JSONObject(read("community-controls/index.json"));
        if(index.getInt("format")!=1)throw new IOException("unknown index");
        return index;
    }
    private static long revision(String version)throws IOException{
        Matcher m=VERSION.matcher(version);
        if(!m.matches())throw new IOException("invalid version");
        long major=Integer.parseInt(m.group(1)),minor=Integer.parseInt(m.group(2));
        int patch=m.group(3)==null?0:Integer.parseInt(m.group(3));
        return (major*10000+minor)*10000+patch;
    }
    private static String notes(JSONObject release){
        String key=UiLang.english()?"notesEn":"notesZh";
        Object value=release.opt(key);
        if(value instanceof org.json.JSONArray){
            StringBuilder out=new StringBuilder();
            org.json.JSONArray lines=(org.json.JSONArray)value;
            for(int i=0;i<lines.length();i++)if(i==0||out.length()>0)out.append(i==0?"":"\n").append(lines.optString(i,""));
            if(out.length()>0)return out.toString();
        }
        return release.optString("notes","");
    }
    private static String read(String path)throws Exception{
        HttpsURLConnection connection=(HttpsURLConnection)new URL(RAW+path).openConnection();
        connection.setConnectTimeout(5000);
        connection.setReadTimeout(6500);
        connection.setInstanceFollowRedirects(false);
        connection.setUseCaches(false);
        try{
            if(connection.getResponseCode()!=200||connection.getContentLength()>32768)
                throw new IOException("unavailable");
            return SomProfiles.read(connection.getInputStream());
        }finally{connection.disconnect();}
    }

    private interface Load<T>{T run()throws Exception;}
    private static <T> void load(Activity app, Load<T> work, Consumer<T> result){
        new Thread(()->{
            T value;
            try{value=work.run();}catch(Exception e){value=null;}
            T output=value;
            app.runOnUiThread(()->{if(!app.isFinishing()&&!app.isDestroyed())result.accept(output);});
        },"DS2-GitHub").start();
    }
    private static String t(String zh,String en){return UiLang.t(zh,en);}
    private static void message(Activity app,String text){Toast.makeText(app,text,Toast.LENGTH_LONG).show();}
    private static void offer(Activity app,String title,String body,String url,String button){
        new AlertDialog.Builder(app).setTitle(title).setMessage(body)
            .setNegativeButton(t("取消","Cancel"),null)
            .setPositiveButton(button,(d,w)->open(app,url)).show();
    }
    private static void open(Activity app,String url){
        try{app.startActivity(new Intent(Intent.ACTION_VIEW,Uri.parse(url)));}
        catch(android.content.ActivityNotFoundException e){message(app,t("没有可用的浏览器","No browser available"));}
    }
}
