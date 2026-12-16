package io.github.ds2port;

import java.io.File;
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/** Android data whitelist and compatibility checks. No code from the PC directory is loaded. */
final class ContentPacks {
    static final String[] BASE = { "DS2DAT0.DAT", "DS2DAT1.DAT", "DS2DAT6.DAT",
            "DS2DAT7.DAT", "DS2DAT8.DAT", "DS2DAT9.DAT" };
    static final String EPISODE = "DS2DAT2.DAT", ICONS = "DS2DAT3.DAT", INI = "MarkerPatch.ini";
    static final String[] OPTIONAL = { EPISODE, ICONS };
    static final int MAX_INI = 64 * 1024;
    boolean severed, icons, marker, invertABXY, skipIntro, fixInputHistory;
    int anisotropy;

    static String canonical(String path, boolean patchOnly) {
        if (path == null || path.contains("..") || path.indexOf(':') >= 0) return null;
        if (INI.equalsIgnoreCase(path)) return INI;
        for (String pack : OPTIONAL) if (pack.equalsIgnoreCase(path)) return pack;
        if (BASE[0].equalsIgnoreCase(path)) return BASE[0];
        if (patchOnly) return null;
        for (String pack : BASE) if (pack.equalsIgnoreCase(path)) return pack;
        if (path.matches("(?i)movies/en/[a-z0-9_. -]+\\.vp6")) return path.toLowerCase(Locale.ROOT);
        return null;
    }

    static boolean complete(File base) {
        if (base == null || !base.isDirectory()) return false;
        for (String pack : BASE) if (new File(base, pack).length() <= 24) return false;
        return new File(base, "movies/en/vt_01_01.vp6").length() > 0;
    }

    // BIGH: LE archive length, BE count/index end, then 12-byte rows at byte 16.
    // A file over 2 GiB is normal. Read only its index and two small entry samples.
    static boolean checkArchive(File file, boolean episode) throws IOException {
        try (RandomAccessFile in = new RandomAccessFile(file, "r")) {
            long size = in.length();
            if (size < 36 || in.readInt() != 0x42494748 ||
                    Integer.toUnsignedLong(Integer.reverseBytes(in.readInt())) != size)
                throw new IOException(file.getName() + " 文件头或长度错误");
            int count = in.readInt(), end = in.readInt();
            if (count <= 0 || count > 1000000 || 24L + count * 12L != end || end > size)
                throw new IOException(file.getName() + " 索引长度错误");
            byte[] buffer = new byte[12 * Math.min(512, count)];
            ByteBuffer index = ByteBuffer.wrap(buffer);
            long stream = -1, level = -1;
            int levelSize = 0;
            for (int first = 0; first < count; first += 512) {
                int bytes = 12 * Math.min(512, count - first);
                in.readFully(buffer, 0, bytes);
                index.rewind();
                for (int pos = 0; pos < bytes; pos += 12) {
                    long offset = Integer.toUnsignedLong(index.getInt());
                    long length = Integer.toUnsignedLong(index.getInt());
                    int key = index.getInt();
                    if (offset < end || length == 0 || offset + length > size)
                        throw new IOException(file.getName() + " 数据越界");
                    // DS2 case-insensitive path hashes, pdlc1_ch01_mng\pdlc1_ch01_mng.str and weller1.lvl.
                    if (key == 0x4f21d71f && length >= 16) stream = offset;
                    if (key == 0x73650f2a && length <= 4096) {
                        level = offset;
                        levelSize = (int)length;
                    }
                }
            }
            if (!episode || stream < 0 || level < 0) return false;
            in.seek(stream);
            if (in.readInt() != 0x33736c6f) return false; // 3slo
            in.seek(level);
            byte[] desc = new byte[levelSize];
            in.readFully(desc);
            List<String> values = new ArrayList<>();
            for (String line : new String(desc, StandardCharsets.US_ASCII).split("\n")) {
                String value = line.split("//", 2)[0].trim();
                if (!value.isEmpty()) values.add(value);
            }
            // Only use the known level descriptor and its original, zero-valued flags.
            return values.size() >= 8 && "3".equals(values.get(0)) &&
                    "0".equals(values.get(3)) && "0".equals(values.get(4)) &&
                    "pdlc1_ch01_mng".equals(values.get(5)) &&
                    "pdlc1_ch01_mng.str".equals(values.get(6)) &&
                    "XONTREALPR_CB22182_E50854D_v3".equals(values.get(7));
        }
    }

    private void settings(File file) throws IOException {
        try (RandomAccessFile in = new RandomAccessFile(file, "r")) {
            long size = in.length();
            if (size <= 0 || size > MAX_INI) throw new IOException("MarkerPatch.ini 长度无效");
            byte[] bytes = new byte[(int)size];
            in.readFully(bytes);
            String section = "";
            for (String raw : new String(bytes, StandardCharsets.UTF_8).replace("\ufeff", "").split("\n")) {
                String line = raw.split("[;#]", 2)[0].trim().toLowerCase(Locale.ROOT);
                if (line.startsWith("[") && line.endsWith("]")) {
                    section = line.substring(1, line.length()-1).trim();
                    continue;
                }
                int equals = line.indexOf('=');
                if (equals <= 0) continue;
                String key = section + "." + line.substring(0, equals).trim();
                String value = line.substring(equals+1).trim();
                if ("graphics.maxanisotropy".equals(key) && value.matches("[0-9]{1,2}"))
                    anisotropy = Math.min(16, Integer.parseInt(value));
                if ("input.invertabxybuttons".equals(key)) invertABXY = "1".equals(value);
                if ("fixes.fixinputhistory".equals(key)) fixInputHistory = "1".equals(value);
                if ("general.skipintro".equals(key)) skipIntro = "1".equals(value);
            }
            marker = true;
        }
    }

    static File pick(File base, File extra, String name) {
        if (extra != null && new File(extra, name).exists()) return new File(extra, name);
        return new File(base, name);
    }

    static ContentPacks inspect(File base, File extra) throws IOException {
        ContentPacks result = new ContentPacks();
        if (extra != null) {
            File[] files = extra.listFiles();
            if (files == null || files.length == 0) throw new IOException("补丁目录为空");
            for (File f : files) {
                if (!f.isFile() || !f.getName().equals(canonical(f.getName(), true)))
                    throw new IOException("补丁目录中有未识别文件 " + f.getName());
            }
        }
        for (String name : BASE) checkArchive(pick(base, extra, name), false);
        File dat2 = pick(base, extra, EPISODE), dat3 = pick(base, extra, ICONS);
        if (dat2.exists()) {
            result.severed = checkArchive(dat2, true);
            if (!result.severed) throw new IOException("2 号包缺少支持的 Severed 开场场景或关卡描述");
        }
        if (dat3.exists()) {
            checkArchive(dat3, false);
            result.icons = true;
        }
        File ini = pick(base, extra, INI);
        if (ini.exists()) result.settings(ini);
        return result;
    }

    String describe() {
        String text = severed ? "Severed 剧情入口（实验）" : "本体";
        if (icons) text += " · 3 号包";
        if (marker) text += "\nMarker Patch 配置（部分支持）"
                + (anisotropy > 0 ? " · AF ×" + anisotropy : "")
                + (fixInputHistory ? " · 摇杆历史修正" : "")
                + (invertABXY ? " · ABXY 互换" : "") + (skipIntro ? " · 跳过片头" : "");
        return text;
    }
}
