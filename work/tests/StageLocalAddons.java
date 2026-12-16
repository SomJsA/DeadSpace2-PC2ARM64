package io.github.ds2port;

import java.io.*;
import java.nio.file.Files;
import java.security.MessageDigest;
import java.util.*;

public final class StageLocalAddons {
    private static byte[] digest(File file) throws Exception {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        byte[] buffer = new byte[1<<20];
        try (InputStream data = new FileInputStream(file)) {
            int read;
            while ((read = data.read(buffer)) > 0) md.update(buffer, 0, read);
        }
        return md.digest();
    }
    public static void main(String[] args) throws Exception {
        File game = new File(args[0]), installed = new File(args[1]), dest = new File(args[2]);
        String[] selected = {"DS2DAT0.DAT", "DS2DAT2.DAT", "DS2DAT3.DAT", "MarkerPatch.ini"};
        if (!ContentPacks.complete(game) || ContentPacks.inspect(game, null).severed) throw new IOException("base");
        ContentPacks pc = ContentPacks.inspect(installed, null);
        if (!pc.severed || !pc.icons || !pc.marker) throw new IOException("expected PC pack");
        Files.createDirectories(dest.getParentFile().toPath());
        if (!dest.exists()) {
            try (DataImport batch = new DataImport(dest, game)) {
                for (String name : selected) {
                    File source = new File(installed, name);
                    try (InputStream stream = new FileInputStream(source)) {
                        batch.copy(name, stream, source.length());
                    }
                }
                System.out.println(batch.publish());
            }
        }
        if (dest.list().length != 4) throw new IOException("unexpected files");
        long total = 0;
        for (String name : selected) {
            File copied = new File(dest, name);
            byte[] actual = digest(copied);
            if (!Arrays.equals(digest(new File(installed, name)), actual)) throw new IOException(name);
            System.out.println(name + " " + copied.length() + " " + HexFormat.of().formatHex(actual));
            total += copied.length();
        }
        ContentPacks active = ContentPacks.inspect(game, dest);
        if (!active.severed || !active.icons || !active.marker || active.invertABXY
                || active.skipIntro || active.anisotropy != 0 || !active.fixInputHistory) throw new IOException("settings");
        System.out.println("PASS original + local overlay, four matching SHA-256 digests, bytes=" + total);
    }
}
