package io.github.ds2port;

import java.io.File;
import java.lang.reflect.Field;
import java.lang.reflect.Modifier;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.regex.*;

/** Exercise the shipping R32 Java loader with one changed setting at a time. */
public final class TestMarkerCoverage {
    private static SortedMap<String,String> state(ContentPacks c) throws Exception {
        SortedMap<String,String> out=new TreeMap<>();
        for (Field f:ContentPacks.class.getDeclaredFields()) {
            if (!Modifier.isStatic(f.getModifiers())) {
                f.setAccessible(true);
                out.put(f.getName(), String.valueOf(f.get(c)));
            }
        }
        return out;
    }
    private static String variant(String key,String val) {
        switch(key) {
            case "Graphics.MaxAnisotropy": return "8";
            case "Graphics.DynamicShadowResolution": return "2048";
            case "Graphics.SSAAScale": return "1.5";
            case "Display.FontScalingFactor": return "1.25";
            case "Display.FOVScale": return "1.1";
            case "Input.GyroSensitivity": return "1.5";
            case "Input.GyroSmoothing": return "0.02";
            case "General.AchievementOverlayKey": return "37";
            case "General.IncreasedEntityPersistenceBodies": return "20";
            case "General.IncreasedEntityPersistenceLimbs": return "30";
            case "Modding.LooseFileThreads": return "2";
            case "Modding.LooseFilePrefetchMB": return "16";
            case "Modding.StreamReadAheadMB": return "4";
            default: return val.equals("0")?"1":"0";
        }
    }
    private static ContentPacks inspect(File base,Path tmp,List<String> lines) throws Exception {
        Files.write(tmp.resolve(ContentPacks.INI),lines,StandardCharsets.UTF_8);
        return ContentPacks.inspect(base,tmp.toFile());
    }
    public static void main(String[] args) throws Exception {
        File base=new File(args[0]);
        Path addons=Path.of(args[1]), work=Path.of(args[2]), out=Path.of(args[3]);
        List<String> lines=Files.readAllLines(addons.resolve(ContentPacks.INI),StandardCharsets.UTF_8);
        if(!ContentPacks.complete(base)) throw new IllegalArgumentException("incomplete base");
        ContentPacks installed=ContentPacks.inspect(base,addons.toFile());
        if(!installed.severed || !installed.marker || !installed.icons || !installed.fixInputHistory)
            throw new IllegalStateException("unexpected R32 reference");
        System.out.println("Full Addons: "+state(installed));
        Map<String,String> controls=Map.of("Input.InvertABXYButtons","invertABXY","General.SkipIntro","skipIntro",
            "Graphics.MaxAnisotropy","anisotropy","Fixes.FixInputHistory","fixInputHistory");
        Path tmp=Files.createTempDirectory(work,"marker-test-");
        try {
            ContentPacks alone=inspect(base,tmp,lines);
            if(alone.severed || !alone.marker || !alone.fixInputHistory)
                throw new IllegalStateException("expected INI alone to be independent of campaign assets");
            SortedMap<String,String> baseline=state(alone);
            System.out.println("INI only: "+baseline);
            List<String> rows=new ArrayList<>();
            rows.add("line,section,key,original,test,changed_field");
            Set<String> keys=new LinkedHashSet<>();
            Pattern field=Pattern.compile("^([a-zA-Z0-9_]+)\\s*=\\s*([^;#]+)");
            String section="";
            int hits=0;
            for (int i=0;i<lines.size();i++) {
                String raw=lines.get(i);
                String line=raw.replace("\uFEFF","").trim();
                if(line.startsWith("[") && line.endsWith("]")) { section=line.substring(1,line.length()-1);continue; }
                Matcher m=field.matcher(line);
                if (!m.find()) continue;
                String name=m.group(1),key=section+"."+name,original=m.group(2).trim();
                if(!keys.add(key)) throw new IllegalArgumentException("duplicate "+key);
                String trial=variant(key,original);
                if (trial.equals(original)) throw new IllegalArgumentException("unchanged "+key);
                lines.set(i,name+" = "+trial);
                SortedMap<String,String> actual=state(inspect(base,tmp,lines));
                lines.set(i,raw);
                List<String> diff=new ArrayList<>();
                for(String f:actual.keySet()) if (!Objects.equals(actual.get(f),baseline.get(f))) diff.add(f);
                String delta=String.join("+",diff);
                if(!delta.equals(controls.getOrDefault(key,"")))throw new AssertionError(key+" "+delta);
                if(!delta.isEmpty()) hits++;
                rows.add((i+1)+","+section+","+name+","+original+","+trial+","+delta);
            }
            if(keys.size()!=82 || hits!=4) throw new AssertionError("Coverage changed");
            Files.write(out.resolve("probe.csv"),rows,StandardCharsets.UTF_8);
            Files.writeString(tmp.resolve(ContentPacks.INI),"[Example]\nUnused=1\n",StandardCharsets.UTF_8);
            ContentPacks unused=ContentPacks.inspect(base,tmp.toFile());
            System.out.println("Only an unknown option: "+state(unused));
            System.out.println("PASS variants="+keys.size()+" changes="+hits+" unchanged="+(keys.size()-hits));
        } finally {
            Files.deleteIfExists(tmp.resolve(ContentPacks.INI));
            Files.delete(tmp);
        }
    }
}
