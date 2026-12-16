package io.github.ds2port;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;

/** Both SAF and Wi-Fi stage one complete selection before switching directories. */
final class DataImport implements AutoCloseable {
    private final File base;
    private final File destination;
    private File stage;
    private boolean failed;
    private int files;

    DataImport(File destination, File base) throws IOException {
        this.destination = destination;
        this.base = base; // non-null when adding a layer to a complete installation
        if (base != null && !ContentPacks.complete(base)) throw new IOException("请先导入完整本体");
        stage = Files.createTempDirectory(destination.getParentFile().toPath(), ".ds2-import-").toFile();
    }

    long copy(String relative, InputStream in, long length) throws IOException {
        if (failed || stage == null) throw new IOException("请重新开始导入");
        failed = true;
        String path = ContentPacks.canonical(relative, base != null);
        if (path == null || in == null) throw new IOException("无效的数据文件");
        File file = new File(stage, path);
        File parent = file.getParentFile();
        if ((!parent.isDirectory() && !parent.mkdirs()) || !file.createNewFile())
            throw new IOException("目标文件重复或无法创建 " + path);
        long max = path.equals(ContentPacks.INI) ? ContentPacks.MAX_INI : 0xffffffffL;
        if (length > max) throw new IOException("文件太大 " + path);
        long copied = 0;
        try (FileOutputStream out = new FileOutputStream(file)) {
            byte[] buffer = new byte[1 << 20];
            while (length <= 0 || copied < length) {
                if (Thread.currentThread().isInterrupted()) throw new IOException("导入中断");
                int want = length <= 0 ? buffer.length : (int)Math.min(buffer.length, length-copied);
                int read = in.read(buffer, 0, want);
                if (read < 0) break;
                if (read == 0 || (copied += read) > max) throw new IOException("文件长度异常 " + path);
                out.write(buffer, 0, read);
            }
        }
        if (copied == 0 || (length > 0 && copied != length)) throw new IOException("文件不完整 " + path);
        ++files;
        failed = false;
        return copied;
    }

    String publish() throws IOException {
        if (failed || files == 0 || stage == null) throw new IOException("没有完整的导入数据");
        if (base == null && !ContentPacks.complete(stage)) throw new IOException("缺少本体数据或开场影片");
        ContentPacks content = ContentPacks.inspect(base == null ? stage : base, base == null ? null : stage);
        File backup = null;
        if (destination.exists()) {
            backup = new File(destination.getParentFile(), destination.getName() + ".previous-" + System.currentTimeMillis());
            if (backup.exists() || !destination.renameTo(backup)) throw new IOException("无法保存上一份数据");
        }
        if (!stage.renameTo(destination)) {
            if (backup != null && !backup.renameTo(destination))
                throw new IOException("切换失败，上一份数据保存在 " + backup);
            throw new IOException("无法启用新数据");
        }
        stage = null;
        return content.describe() + (backup == null ? "" : "\n旧目录保留为 " + backup.getName());
    }

    // Remove only this transaction's temporary files, never a user's existing installation.
    @Override public void close() {
        if (stage == null) return;
        File movies = new File(stage, "movies"), en = new File(movies, "en");
        for (File dir : new File[]{en, movies, stage}) {
            File[] items = dir.listFiles();
            if (items != null) for (File item : items) if (item.isFile()) item.delete();
            dir.delete();
        }
        stage = null;
    }
}
