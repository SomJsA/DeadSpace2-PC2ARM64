package io.github.ds2port;
import android.content.Context;
import android.content.SharedPreferences;
import java.io.*;
import java.nio.charset.StandardCharsets;
import org.json.*;
import static io.github.ds2port.SomLayout.*;

/** Only whitelisted button settings cross the document boundary. Profiles never share storage. */
final class SomProfiles {
    static final int SOM=3,DV=4;
    static boolean supports(int m){return m==SOM||m==DV;}
    static String file(boolean dv){return dv?"dvji.layout.v1":"somjs.layout.v1";}
    static String read(InputStream in)throws IOException{
        if(in==null)throw new IOException("missing document");
        try(InputStream input=in;ByteArrayOutputStream out=new ByteArrayOutputStream()){
            byte[] b=new byte[2048];int n;
            while((n=input.read(b))>0){
                if(n+out.size()>32768)throw new IOException("large document");
                out.write(b,0,n);
            }
            return out.toString("UTF-8");
        }
    }
    static int choice(int n,int[] allowed)throws IOException{
        for(int x:allowed)if(n==x)return n;
        throw new IOException("unknown value");
    }
    static boolean bool(JSONObject obj,String k,boolean d)throws Exception{
        return obj.has(k)?(Boolean)obj.get(k):d;
    }
    static float fraction(JSONObject b,String k)throws Exception{
        double f=b.getDouble(k);
        if(!(f>=0&&f<=1))throw new IOException("position");
        return (float)f;
    }
    static SomLayout decode(boolean dv,String source)throws Exception{
        // Cap nesting before parsing externally supplied JSON.
        source=source.trim();
        if(!source.startsWith("{")||!source.endsWith("}"))throw new IOException("object");
        int depth=0;
        boolean quoted=false;
        for(int i=0;i<source.length();i++){
            char ch=source.charAt(i);
            if(ch=='"'){quoted=!quoted;continue;}
            if(ch=='/'||ch=='#'||ch==39||ch==92)throw new IOException("nonstandard");
            if(quoted)continue;
            if(depth==0&&i>0)throw new IOException("trailing input");
            if(ch=='{'||ch=='['){if(++depth>6)throw new IOException("nested");}
            if(ch=='}'||ch==']'){if(--depth<0)throw new IOException("invalid");}
        }
        if(quoted||depth!=0)throw new IOException("invalid");
        JSONObject o=new JSONObject(source);
        SomLayout q=new SomLayout(dv);
        if(o.getInt("format")!=1||!q.id().equals(o.getString("profile")))throw new IOException("wrong profile");
        q.aimSpeed=choice(o.getInt("aimSpeed"),SPEEDS);
        q.holdMs=choice(o.getInt("holdMs"),HOLDS);
        q.edge=bool(o,"edge",q.edge);
        // Old SomJs files always carried an unused project=false. Keep their tap-to-throw.
        q.project=bool(o,dv?"project":"somThrow",!dv);
        q.compactTop=bool(o,"compactTop",true);
        q.rigLocator=bool(o,"rigLocator",q.rigLocator);
        q.navAlways=bool(o,"navAlways",dv);q.pauseAlways=bool(o,"pauseAlways",dv);
        q.haptic=bool(o,"haptic",true);q.swipes=bool(o,"swipes",true);
        q.autoDisarm=bool(o,"autoDisarm",true);
        q.interactionDisarm=bool(o,"interactionDisarm",true);
        q.kinesisDisarm=bool(o,"kinesisDisarm",true);
        q.gravityButton=bool(o,"gravityButton",true);
        q.recenterButton=bool(o,"recenterButton",true);
        q.flightVertical=bool(o,"flightVertical",false);
        JSONArray a=o.getJSONArray("actions");
        if(a.length()!=q.map.length)throw new IOException("mapping");
        for(int i=0;i<q.map.length;i++){
            int n=a.getInt(i);if(n<0||n>=ACTIONS.length)throw new IOException("action");
            q.map[i]=n;
        }
        JSONObject keys=o.getJSONObject("buttons");
        for(int k=0;k<COUNT;k++){
            if(!keys.has(IDS[k]))continue;
            JSONObject b=keys.getJSONObject(IDS[k]);
            if(b.has("x")||b.has("y")){
                q.nx[k]=fraction(b,"x");q.ny[k]=fraction(b,"y");
            }
            q.size[k]=choice(b.optInt("size",q.size[k]),SIZES);
            q.alpha[k]=choice(b.optInt("alpha",q.alpha[k]),ALPHAS);
            q.area[k]=choice(b.optInt("area",q.area[k]),SIZES);
            q.hidden[k]=k!=RIG&&bool(b,"hidden",q.hidden[k]);
        }
        // Existing profiles that disabled the entire ammo zone keep it off.
        q.standbyMode=o.has("standbyReload")?choice(o.getInt("standbyReload"),
            new int[]{RELOAD_SHOW,RELOAD_HIDE,RELOAD_OFF}):q.hidden[MAG]?RELOAD_OFF:RELOAD_SHOW;
        if(!q.edge&&q.hidden[AIM])q.hidden[AIM]=false;
        return q;
    }
    static String encode(SomLayout q)throws JSONException{
        JSONObject o=new JSONObject(),buttons=new JSONObject();
        o.put("format",1).put("profile",q.id()).put("aimSpeed",q.aimSpeed).put("holdMs",q.holdMs)
         .put("edge",q.edge).put(q.dv?"project":"somThrow",q.project).put("compactTop",q.compactTop).put("rigLocator",q.rigLocator).put("navAlways",q.navAlways)
         .put("pauseAlways",q.pauseAlways).put("haptic",q.haptic).put("swipes",q.swipes)
         .put("autoDisarm",q.autoDisarm).put("interactionDisarm",q.interactionDisarm)
         .put("kinesisDisarm",q.kinesisDisarm).put("standbyReload",q.standbyMode)
         .put("gravityButton",q.gravityButton).put("recenterButton",q.recenterButton).put("flightVertical",q.flightVertical);
        JSONArray a=new JSONArray();for(int n:q.map)a.put(n);o.put("actions",a);
        for(int k=0;k<COUNT;k++){
            JSONObject b=new JSONObject();
            if(q.custom(k))b.put("x",q.nx[k]).put("y",q.ny[k]);
            b.put("hidden",q.hidden[k]).put("size",q.size[k]).put("alpha",q.alpha[k]).put("area",q.area[k]);
            buttons.put(IDS[k],b);
        }
        return o.put("buttons",buttons).toString(2)+"\n";
    }
    static SomLayout factory(Context c,boolean dv){
        try{return decode(dv,read(c.getAssets().open("controls/"+(dv?"dv":"somjs")+".json")));}
        catch(Exception e){android.util.Log.w("SomJs","Using built-in defaults");return new SomLayout(dv);}
    }
    static SomLayout load(Context c,boolean dv){
        SharedPreferences p=c.getSharedPreferences(file(dv),Context.MODE_PRIVATE);
        Object raw=p.getAll().get("profile46");
        if(raw instanceof String)try{return decode(dv,(String)raw);}catch(Exception ignored){}
        SomLayout q=factory(c,dv);
        if(!dv)for(int k=0;k<=PAUSE;k++){
            Object x=p.getAll().get("x"+k),y=p.getAll().get("y"+k);
            if(x instanceof Float&&y instanceof Float&&(float)x>=0&&(float)y>=0&&(float)x<=1&&(float)y<=1){
                q.nx[k]=(float)x;q.ny[k]=(float)y;
            }
        }
        return q;
    }
    static boolean save(Context c,SomLayout q){
        try{
            SharedPreferences.Editor e=c.getSharedPreferences(file(q.dv),Context.MODE_PRIVATE).edit();
            if(!q.dv)for(int k=0;k<=PAUSE;k++)e.putFloat("x"+k,q.nx[k]).putFloat("y"+k,q.ny[k]);
            return e.putString("profile46",encode(q)).commit();
        }catch(Exception ex){return false;}
    }
}
