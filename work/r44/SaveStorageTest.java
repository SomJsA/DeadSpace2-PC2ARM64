package io.github.ds2port;
import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;

public final class SaveStorageTest {
    static void expectError(Path d) throws Exception {
        try { SaveStorage.prepare(d==null ? null : d.toFile()); }
        catch (IOException e) {return;}
        throw new AssertionError("expected failure");
    }
    static void ok(boolean b) {
        if(!b)throw new AssertionError("storage invariant");
    }
    static int names(Path d) throws Exception {
        try(java.util.stream.Stream<Path> entries=Files.list(d)){return (int)entries.count();}
    }
    public static void main(String[] args) throws Exception {
        Path workspace=Paths.get(args[0]), save=Paths.get("Documents","EA Games","Dead Space 2");
        for (int depth=0;depth<=3;depth++) {
            Path root=Files.createDirectory(workspace.resolve("depth"+depth));
            if (depth>0) Files.createDirectories(root.resolve(save.subpath(0,depth)));
            ok(SaveStorage.prepare(root.toFile())==3-depth);
            Path dir=root.resolve(save);
            ok(names(dir)==0);
            byte[] sample=new byte[420288];new Random(131).nextBytes(sample);
            Path slot=dir.resolve("ds_slot_01.deadspace2saved"), other=dir.resolve(".ds2-check-other.tmp");
            Files.write(slot,sample);Files.write(other,new byte[]{25});
            long mtime=Files.getLastModifiedTime(slot).toMillis();
            for(int k=0;k<3;k++)ok(SaveStorage.prepare(root.toFile())==0);
            ok(Files.getLastModifiedTime(slot).toMillis()==mtime&&Arrays.equals(sample,Files.readAllBytes(slot)));
            ok(names(dir)==2&&Files.readAllBytes(other)[0]==25);
        }
        System.out.println("PASS missing 3/2/1 levels, pre-existing folder, repeat check, 420288-byte existing slot bytes+mtime and unrelated files preserved, no temp residue");
        expectError(null);
        expectError(workspace.resolve("missing-app-root"));
        for (int depth=0;depth<3;depth++) {
            Path dir=Files.createDirectory(workspace.resolve("collision"+depth));
            Path hit=dir.resolve(save.subpath(0,depth+1));
            Files.createDirectories(hit.getParent());
            Files.write(hit,new byte[]{64,77});
            expectError(dir);
            ok(Arrays.equals(Files.readAllBytes(hit),new byte[]{64,77}));
        }
        System.out.println("PASS absent volume and non-directory at every level, never replace existing object");
        Path mixed=Files.createDirectory(workspace.resolve("case"));
        Path initial=Files.createDirectories(mixed.resolve("Documents/ea games/Dead space 2"));
        ok(SaveStorage.prepare(mixed.toFile())==0);
        ok(names(initial)==0&&names(initial.getParent())==1&&names(mixed.resolve("Documents"))==1);
        Path race=Files.createDirectory(workspace.resolve("concurrent"));
        ExecutorService exec=Executors.newFixedThreadPool(4);
        try{
            List<Future<Integer>> res=new ArrayList<>();
            for(int n=0;n<8;n++)res.add(exec.submit(()->SaveStorage.prepare(race.toFile())));
            int made=0;
            for(Future<Integer> b:res)made+=b.get();
            ok(made==3&&names(race.resolve(save))==0);
        }finally{exec.shutdownNow();}
        System.out.println("PASS case-insensitive reuse and parallel startup");
    }
}
