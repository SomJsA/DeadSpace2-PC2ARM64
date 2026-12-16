package io.github.ds2port;

import java.io.*;
import java.nio.file.*;
import java.security.*;
import java.util.*;
import java.util.stream.Stream;

/** Offline R32 EA validation. Only write to a private, disposable test directory. */
public final class TestEAImport {
    private static void add(Map<String,Path> files, Path base, boolean patchOnly) throws IOException {
        try (Stream<Path> all=Files.walk(base,3)) {
            for (Path p : (Iterable<Path>)all.filter(x -> Files.isRegularFile(x,LinkOption.NOFOLLOW_LINKS))::iterator) {
                String name=ContentPacks.canonical(base.relativize(p).toString().replace('\\','/'),patchOnly);
                if(name!=null) files.put(name,p);
            }
        }
    }

    private static void verifyFlags(ContentPacks p, boolean patched) throws IOException {
        if (p.severed!=patched || p.marker!=patched || p.icons!=patched || p.fixInputHistory!=patched)
            throw new IOException("Unexpected content: "+p.describe());
    }

    private static void copyCheck(Path root, Map<String,Path> selected, boolean patched) throws Exception {
        Path scratch=Files.createTempDirectory(root,"import-");
        Path dest=scratch.resolve("DS2");
        long total=0;
        Map<String,byte[]> expected=new LinkedHashMap<>();
        try {
            try(DataImport batch=new DataImport(dest.toFile(),null)) {
                for(Map.Entry<String,Path> entry:selected.entrySet()) {
                    String name=entry.getKey();
                    Path path=entry.getValue();
                    MessageDigest md=MessageDigest.getInstance("SHA-256");
                    try(InputStream in=new DigestInputStream(Files.newInputStream(path),md)) {
                        total+=batch.copy(name,in,Files.size(path));
                    }
                    expected.put(name,md.digest());
                }
                System.out.println("Import "+selected.size()+" items, "+total+" bytes. "+batch.publish().replace('\n',' '));
            }
            if(!ContentPacks.complete(dest.toFile())) throw new IOException("incomplete");
            verifyFlags(ContentPacks.inspect(dest.toFile(),null),patched);
            for (String name:selected.keySet()) {
                MessageDigest md=MessageDigest.getInstance("SHA-256");
                try(InputStream in=new DigestInputStream(Files.newInputStream(dest.resolve(name)),md)) {
                    in.transferTo(OutputStream.nullOutputStream());
                }
                if(!MessageDigest.isEqual(expected.get(name),md.digest())) throw new IOException("Mismatch "+name);
            }
            System.out.println("PASS import and readback "+expected.size()+"/"+selected.size());
        } finally {
            // Only the allowlisted names in the per-test output, never inputs or existing installations.
            for(String name:selected.keySet()) {
                Path p=dest.resolve(name).normalize();
                if(!p.startsWith(dest)) throw new IOException("outside");
                Files.deleteIfExists(p);
            }
            for(String name: new String[]{"movies/en","movies",""}) Files.deleteIfExists(dest.resolve(name));
            Files.delete(scratch);
            System.out.println("Test folder removed.");
        }
    }

    public static void main(String[] args) throws Exception {
        Path ea=Path.of(args[0]), extra=Path.of(args[1]), root=Path.of(args[2]).toRealPath();
        if(!ContentPacks.complete(ea.toFile()))throw new IOException("Incomplete EA installation");
        verifyFlags(ContentPacks.inspect(ea.toFile(),null),false);
        verifyFlags(ContentPacks.inspect(ea.toFile(),extra.toFile()),true);
        System.out.println("PASS stock EA and EA + R32 Addons mounted separately");
        Map<String,Path> selected=new TreeMap<>();
        add(selected,ea,false);
        if(selected.size()!=69) throw new IOException("EA file count "+selected.size());
        copyCheck(root,selected,false);
        add(selected,extra,true);
        if(selected.size()!=72 || !selected.get("DS2DAT0.DAT").startsWith(extra)) throw new IOException("Wrong override");
        copyCheck(root,selected,true);
    }
}
