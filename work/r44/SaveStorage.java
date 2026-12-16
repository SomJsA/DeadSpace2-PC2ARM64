package io.github.ds2port;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.file.Files;

/** Prepares the Win32 host's Documents mount, never the imported game folder. */
final class SaveStorage {
    private SaveStorage() {}
    private static final long SLOT_BYTES = 420288; // Observed PC and Android save size.
    private static final String[] PARTS = {"Documents", "EA Games", "Dead Space 2"};

    // The host mounts Documents by name, then resolves guest components ignoring case.
    private static File child(File dir, String component, boolean folded) throws IOException {
        File f = new File(dir, component);
        if (folded && !f.exists()) {
            File[] existing = dir.listFiles((parent, name) -> component.equalsIgnoreCase(name));
            if (existing == null) throw new IOException("无法读取存档目录。请检查手机存储是否可用。");
            if (existing.length > 1) throw new IOException("发现多个大小写不同的存档目录，请保留原文件并反馈。");
            if (existing.length == 1) f = existing[0];
        }
        if (Files.isSymbolicLink(f.toPath()) || (f.exists() && !f.isDirectory()))
            throw new IOException("存档路径被同名文件或链接占用（" + component + "）。已保留原文件。");
        return f;
    }

    /** Returns the number of new directories. The only file touched is a unique non-slot probe. */
    static int prepare(File data) throws IOException {
        if (data == null || !data.isDirectory())
            throw new IOException("应用存储暂时不可用，请检查手机存储后重试。");
        File dir = data;
        int created = 0;
        for (int i=0; i<PARTS.length; i++) {
            dir = child(dir, PARTS[i], i!=0);
            if (!dir.isDirectory()) {
                if (dir.mkdir()) created++;
                else if (!dir.isDirectory() || Files.isSymbolicLink(dir.toPath()))
                    throw new IOException("无法创建存档目录（" + PARTS[i] + "）。请检查手机存储空间。");
            }
        }
        long free = dir.getUsableSpace();
        if (free>0 && free<SLOT_BYTES) throw new IOException("剩余空间不足以写入一个存档，请先释放空间。");
        File probe = null;
        try {
            probe = File.createTempFile(".ds2-check-", ".tmp", dir);
            try (FileOutputStream out = new FileOutputStream(probe)) { out.write(0x5a); }
            try (FileInputStream in = new FileInputStream(probe)) {
                if (in.read()!=0x5a || in.read()!=-1) throw new IOException("readback mismatch");
            }
        } catch (IOException failure) {
            throw new IOException("存档目录读写检查失败，请检查手机可用空间后重试。", failure);
        } finally {
            if (probe!=null && !probe.delete() && probe.exists())
                throw new IOException("无法清理存档目录中的临时检查文件，请检查存储状态。");
        }
        return created;
    }
}
