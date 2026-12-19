package io.github.ds2port;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.Arrays;
import org.json.JSONObject;

public class ProfileTest {
    static int checks;
    static void check(boolean b) {
        if (!b) throw new AssertionError("check " + checks);
        checks++;
    }
    static void reject(boolean dv,String json) throws Exception {
        try { SomProfiles.decode(dv,json); }
        catch (IOException | org.json.JSONException ok) { checks++; return; }
        throw new AssertionError("invalid profile accepted");
    }
    public static void main(String[] args) throws Exception {
        check(!SomProfiles.file(false).equals(SomProfiles.file(true)));
        for (boolean dv : new boolean[]{false,true}) {
            String json=SomProfiles.read(Files.newInputStream(Paths.get(args[0],dv?"dv.json":"somjs.json")));
            SomLayout q=SomProfiles.decode(dv,json);
            check(q.dv==dv && q.edge==dv && q.navAlways==dv);
            check(q.compactTop && q.project==!dv);
            check(q.rigLocator);
            JSONObject legacy=new JSONObject(json);
            legacy.remove("compactTop");
            legacy.remove("rigLocator");
            legacy.remove("somThrow");
            legacy.put("project",false);
            SomLayout old=SomProfiles.decode(dv,legacy.toString());
            check(old.project==!dv && old.compactTop);
            check(old.rigLocator);
            q.rigLocator=false;
            q.compactTop=false;
            q.project=dv;
            q.map[2]=6;
            reject(!dv,json);
            reject(dv,new JSONObject(json).put("format",2).toString());
            reject(dv,new JSONObject(json).put("holdMs",501).toString());
            reject(dv,new JSONObject(json).put("aimSpeed",41).toString());
            reject(dv,json+json);
            JSONObject bad=new JSONObject(json);
            bad.getJSONArray("actions").put(2,99);
            reject(dv,bad.toString());
            bad=new JSONObject(json);
            bad.getJSONObject("buttons").put("ammo",new JSONObject().put("x",1.3).put("y",0.2));
            reject(dv,bad.toString());
            q.aimSpeed=85;
            q.holdMs=180;
            q.map[1]=8;
            q.swipes=false;
            q.haptic=false;
            for(int i=0;i<SomLayout.COUNT;i++){
                q.nx[i]=(float)i/(SomLayout.COUNT-1);
                q.ny[i]=1-q.nx[i];
                q.area[i]=122;
                q.size[i]=115;
                q.alpha[i]=55;
            }
            String encoded=SomProfiles.encode(q);
            SomLayout x=SomProfiles.decode(dv,encoded);
            check(!x.compactTop && x.project==dv && x.map[2]==6);
            check(!x.rigLocator && x.navAlways==q.navAlways);
            check(x.dv==dv && !x.swipes && !x.haptic && x.aimSpeed==85 && x.holdMs==180);
            check(Arrays.equals(x.nx,q.nx) && Arrays.equals(x.ny,q.ny));
            check(Arrays.equals(x.area,q.area) && Arrays.equals(x.size,q.size));
            check(Arrays.equals(x.alpha,q.alpha) && Arrays.equals(x.map,q.map));
            check(Arrays.equals(x.hidden,q.hidden));
            check(SomProfiles.encode(x).equals(encoded));
        }
        check(SomProfiles.read(new ByteArrayInputStream(new byte[32768])).length()==32768);
        try { SomProfiles.read(new ByteArrayInputStream(new byte[32769])); throw new AssertionError("size"); }
        catch (IOException ok) { checks++; }
        System.out.println("PASS "+checks+" profile checks, both templates and edited values, isolated by scheme");
    }
}
