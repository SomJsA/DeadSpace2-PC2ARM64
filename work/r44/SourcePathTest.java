package io.github.ds2port;

import java.io.*;
import java.nio.file.*;
import java.util.Arrays;

/** Only directory selection uses synthetic game-shaped fixtures. No asset parsing. */
public class SourcePathTest {
    static Path fixture(Path files,String leaf) throws IOException {
        Path root = files.resolve(leaf);
        Files.createDirectories(root.resolve("movies/en"));
        for(String dat:ContentPacks.BASE) Files.write(root.resolve(dat), new byte[36]);
        Files.write(root.resolve("movies/en/vt_01_01.vp6"),new byte[]{1});
        return root;
    }
    static void ok(boolean b) {
        if(!b) throw new AssertionError("storage binding");
    }
    public static void main(String[] args) throws Exception {
        Path folder=Paths.get(args[0]);
        Path files=Files.createDirectory(folder.resolve("files"));
        android.content.Context context=new android.content.Context(files.toFile());
        Path original=fixture(files,"game"), imported=fixture(files,"DS2");
        Path patch=Files.createDirectory(files.resolve("Addons"));
        Path save=files.resolve("Documents/EA Games/Dead Space 2");
        Path active=save.resolve("ds_slot_01.deadspace2saved");
        byte[] seed=new byte[420288];Arrays.fill(seed,(byte)122);
        int count=0;
        for(boolean useOriginal : new boolean[]{false,true}){
            File source=GameFiles.find(context,useOriginal);
            ok(source.toPath().equals(useOriginal?original:imported));
            for(boolean addon:new boolean[]{false,true}){
                File extra=GameFiles.addons(source,addon);
                ok(addon?extra.toPath().equals(patch):extra==null);
                int made=SaveStorage.prepare(source.getParentFile());
                ok(made==(count==0?3:0));
                if(count++==0) Files.write(active,seed,StandardOpenOption.CREATE_NEW);
                ok(Arrays.equals(seed,Files.readAllBytes(active)));
            }
        }
        // Replacing a Wi-Fi game installation cannot change the profile root.
        Files.move(imported,files.resolve("DS2.previous-fixture"));
        ok(GameFiles.find(context,false).toPath().equals(original));
        fixture(files,"DS2");
        File replacement=GameFiles.find(context,false);
        ok(replacement.toPath().equals(imported)&&SaveStorage.prepare(replacement.getParentFile())==0);
        ok(Arrays.equals(seed,Files.readAllBytes(active)));
        for(Path path:new Path[]{original,imported,files.resolve("DS2.previous-fixture"),patch}){
            ok(!Files.exists(path.resolve("Documents")));
        }
        System.out.println("PASS production GameFiles and SaveStorage against synthetic external-files root");
        System.out.println("PASS Wi-Fi DS2, game, optional Addons, fallback and directory replacement all reuse one Documents folder and keep existing slot");
    }
}
