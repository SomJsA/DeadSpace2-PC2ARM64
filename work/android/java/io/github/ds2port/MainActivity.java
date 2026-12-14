package io.github.ds2port;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.DialogInterface;
import android.content.Intent;
import android.content.SharedPreferences;
import android.database.Cursor;
import android.graphics.Color;
import android.graphics.Typeface;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.ParcelFileDescriptor;
import android.os.StatFs;
import android.provider.DocumentsContract;
import android.util.Log;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * Internal Android candidate for Dead Space 2.
 *
 * Data sources:
 *  - "select folder" (ACTION_OPEN_DOCUMENT_TREE): read the original data in place;
 *  - "import": one-time copy of that folder into the app's own storage;
 *  - "Wi-Fi import": a local HTTP page where a PC browser uploads the whole folder;
 *  - "external read": validate what is already in the app's own data directory.
 * The APK ships no game data and has no all-files permission.
 */
public class MainActivity extends Activity {
    private static final String TAG = "DS2Port";
    private static final int REQUEST_TREE = 1001;
    private static final String KEY_TREE = "tree_uri";
    private static final int WIFI_PORT = 8088;
    private static final long MAX_WIFI_BYTES = 14L * 1024 * 1024 * 1024;

    private static final String[] EXPECTED_DATS = {
            "DS2DAT0.DAT", "DS2DAT1.DAT", "DS2DAT6.DAT",
            "DS2DAT7.DAT", "DS2DAT8.DAT", "DS2DAT9.DAT"
    };

    static {
        System.loadLibrary("ds2core");
    }

    private TextView statusView;
    private TextView resultView;
    private Button pickButton;
    private Button importButton;
    private Button wifiButton;
    private Button localButton;
    private Button validateButton;
    private Button clearDataButton;
    private Button clearButton;
    private SharedPreferences prefs;
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private final Handler ui = new Handler(Looper.getMainLooper());
    private volatile boolean busy = false;
    private volatile boolean cancelImport = false;
    private WifiImportServer wifiServer;

    private static final class Doc {
        final String id;
        final String name;
        final String mime;
        final long size;

        Doc(String id, String name, String mime, long size) {
            this.id = id;
            this.name = name;
            this.mime = mime;
            this.size = size;
        }

        boolean isDir() {
            return DocumentsContract.Document.MIME_TYPE_DIR.equals(mime);
        }
    }

    private static final class AotResult {
        String text = "";
        int total = 0;
        int passed = 0;
        int resolved = 0;
    }

    private static final class DirScan {
        final List<File> dats = new ArrayList<>();
        final List<File> vp6 = new ArrayList<>();
        final List<String> missing = new ArrayList<>();
        boolean hasMoviesDir;
        boolean hasEnDir;
    }

    private static final class TreeScan {
        final List<Doc> dats = new ArrayList<>();
        final List<Doc> vp6 = new ArrayList<>();
        final List<String> missing = new ArrayList<>();
        boolean hasMoviesDir;
        boolean hasEnDir;
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        prefs = getSharedPreferences("ds2port", MODE_PRIVATE);
        adoptIntentTree();
        setContentView(buildUi());
        showSavedSelection();
        worker.execute(new Runnable() {
            @Override
            public void run() {
                AotResult aot = runAotChecks();
                Log.i(TAG, "startup aot: " + aot.text.replace('\n', ' '));
                postResult("启动自检（ARM64 上执行的原 PC 代码）:\n" + aot.text);
            }
        });
    }

    @Override
    protected void onDestroy() {
        stopWifiImport();
        worker.shutdownNow();
        super.onDestroy();
    }

    // ---------------------------------------------------------------- UI

    private int dp(int value) {
        return (int) (getResources().getDisplayMetrics().density * value + 0.5f);
    }

    private View buildUi() {
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(dp(20), dp(20), dp(20), dp(20));
        root.setBackgroundColor(Color.rgb(18, 20, 24));

        TextView title = new TextView(this);
        title.setText("死亡空间 2 · 安卓 ARM64 内部候选");
        title.setTextColor(Color.WHITE);
        title.setTextSize(TypedValue.COMPLEX_UNIT_SP, 20);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        root.addView(title);

        TextView subtitle = new TextView(this);
        subtitle.setText("读取你原有的 PC 数据包（DS2DAT*.DAT 与 movies/en）：可原地读取、"
                + "导入到本机、或从 PC 浏览器 Wi-Fi 上传。不复制时数据留在原位；"
                + "导入和上传只写入本应用私有目录。");
        subtitle.setTextColor(Color.rgb(170, 178, 190));
        subtitle.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        subtitle.setPadding(0, dp(6), 0, dp(14));
        root.addView(subtitle);

        statusView = new TextView(this);
        statusView.setTextColor(Color.rgb(200, 210, 225));
        statusView.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        statusView.setPadding(0, 0, 0, dp(12));
        root.addView(statusView);

        LinearLayout row1 = new LinearLayout(this);
        row1.setOrientation(LinearLayout.HORIZONTAL);
        pickButton = addButton(row1, "选择目录读取", new Runnable() {
            @Override
            public void run() {
                pickDirectory();
            }
        });
        importButton = addButton(row1, "导入到本机", new Runnable() {
            @Override
            public void run() {
                startImport();
            }
        });
        wifiButton = addButton(row1, "Wi-Fi 导入", new Runnable() {
            @Override
            public void run() {
                toggleWifiImport();
            }
        });
        root.addView(row1);

        LinearLayout row2 = new LinearLayout(this);
        row2.setOrientation(LinearLayout.HORIZONTAL);
        localButton = addButton(row2, "外读本机数据", new Runnable() {
            @Override
            public void run() {
                startLocalValidation();
            }
        });
        validateButton = addButton(row2, "开始校验", new Runnable() {
            @Override
            public void run() {
                startValidation();
            }
        });
        clearDataButton = addButton(row2, "清理本机", new Runnable() {
            @Override
            public void run() {
                confirmClearLocal();
            }
        });
        root.addView(row2);

        LinearLayout row3 = new LinearLayout(this);
        row3.setOrientation(LinearLayout.HORIZONTAL);
        clearButton = addButton(row3, "撤销目录授权", new Runnable() {
            @Override
            public void run() {
                clearSelection();
            }
        });
        root.addView(row3);

        resultView = new TextView(this);
        resultView.setTextColor(Color.rgb(150, 210, 170));
        resultView.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11);
        resultView.setTypeface(Typeface.MONOSPACE);
        resultView.setTextIsSelectable(true);
        resultView.setPadding(0, dp(14), 0, dp(10));
        root.addView(resultView);

        TextView footer = new TextView(this);
        footer.setText("数据目录：\n· 原地读取：系统选择器授权的文件夹（只读，不复制）\n"
                + "· 本机导入目录：" + localDataDirPath() + "\n"
                + "· Wi-Fi 导入：PC 浏览器打开应用显示的地址，选择游戏文件夹上传\n"
                + "本版本只读取并校验原始数据，尚未运行游戏逻辑。无全盘权限；"
                + "Wi-Fi 导入只在局域网内监听，关闭后端口即释放。");
        footer.setTextColor(Color.rgb(140, 146, 158));
        footer.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11);
        root.addView(footer);

        ScrollView scroll = new ScrollView(this);
        scroll.setBackgroundColor(Color.rgb(18, 20, 24));
        scroll.addView(root);
        return scroll;
    }

    private Button addButton(LinearLayout row, String text, final Runnable action) {
        Button button = new Button(this);
        button.setText(text);
        button.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                action.run();
            }
        });
        row.addView(button, new LinearLayout.LayoutParams(0,
                ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        return button;
    }

    private void post(final String text, final int color) {
        ui.post(new Runnable() {
            @Override
            public void run() {
                statusView.setTextColor(color);
                statusView.setText(text);
            }
        });
    }

    private void postResult(final String text) {
        ui.post(new Runnable() {
            @Override
            public void run() {
                resultView.setText(text);
            }
        });
    }

    private void toast(final String text) {
        ui.post(new Runnable() {
            @Override
            public void run() {
                Toast.makeText(MainActivity.this, text, Toast.LENGTH_LONG).show();
            }
        });
    }

    // ------------------------------------------------------------ storage

    private File localDataDir() {
        File base = getExternalFilesDir(null);
        if (base == null) base = getFilesDir();
        return new File(base, "DS2");
    }

    private String localDataDirPath() {
        return localDataDir().getAbsolutePath();
    }

    private String formatBytes(long bytes) {
        if (bytes >= 1024L * 1024L * 1024L) {
            return String.format(Locale.ROOT, "%.2f GB", bytes / 1073741824.0);
        }
        if (bytes >= 1024L * 1024L) {
            return String.format(Locale.ROOT, "%.1f MB", bytes / 1048576.0);
        }
        return (bytes / 1024L) + " KB";
    }

    private DirScan scanLocalDir() {
        DirScan scan = new DirScan();
        File dir = localDataDir();
        if (!dir.isDirectory()) return scan;
        for (String name : EXPECTED_DATS) {
            File file = new File(dir, name);
            if (file.isFile() && file.length() > 0) scan.dats.add(file);
            else scan.missing.add(name);
        }
        File movies = new File(dir, "movies");
        scan.hasMoviesDir = movies.isDirectory();
        File en = new File(movies, "en");
        scan.hasEnDir = en.isDirectory();
        if (scan.hasEnDir) {
            File[] files = en.listFiles();
            if (files != null) {
                for (File file : files) {
                    if (file.isFile() && file.getName().toLowerCase(Locale.ROOT).endsWith(".vp6")) {
                        scan.vp6.add(file);
                    }
                }
                Collections.sort(scan.vp6, new Comparator<File>() {
                    @Override
                    public int compare(File a, File b) {
                        return a.getName().compareToIgnoreCase(b.getName());
                    }
                });
            }
        }
        return scan;
    }

    private boolean hasLocalData() {
        DirScan scan = scanLocalDir();
        return !scan.dats.isEmpty() || !scan.vp6.isEmpty();
    }

    private long freeBytes(File dir) {
        try {
            File probe = dir;
            while (probe != null && !probe.exists()) probe = probe.getParentFile();
            if (probe == null) return -1;
            StatFs stat = new StatFs(probe.getAbsolutePath());
            return stat.getAvailableBytes();
        } catch (Throwable t) {
            return -1;
        }
    }

    // ------------------------------------------------------- tree access

    private void pickDirectory() {
        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE);
        intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION
                | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION
                | Intent.FLAG_GRANT_PREFIX_URI_PERMISSION);
        try {
            startActivityForResult(intent, REQUEST_TREE);
        } catch (ActivityNotFoundException e) {
            post("此设备没有系统文件选择器，无法选择目录。", Color.rgb(235, 120, 120));
        }
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode != REQUEST_TREE || resultCode != RESULT_OK || data == null
                || data.getData() == null) {
            return;
        }
        Uri tree = data.getData();
        try {
            int takeFlags = data.getFlags() & Intent.FLAG_GRANT_READ_URI_PERMISSION;
            getContentResolver().takePersistableUriPermission(tree, takeFlags);
        } catch (SecurityException e) {
            Log.w(TAG, "persist permission failed", e);
            toast("系统未允许长期保留授权，下次可能需重选。");
        }
        prefs.edit().putString(KEY_TREE, tree.toString()).apply();
        post("已选择目录：" + tree, Color.rgb(200, 210, 225));
        showSavedSelection();
    }

    // A tree URI delivered by an explicit intent (used by the automated device
    // test). Normal users always go through the system picker.
    private void adoptIntentTree() {
        Intent intent = getIntent();
        Uri data = intent == null ? null : intent.getData();
        if (data == null) return;
        String value = data.toString();
        if (!value.contains("/tree/")) return;
        try {
            int flags = intent.getFlags() & Intent.FLAG_GRANT_READ_URI_PERMISSION;
            getContentResolver().takePersistableUriPermission(data, flags);
        } catch (Exception e) {
            Log.w(TAG, "tree grant is transient or not persistable", e);
        }
        prefs.edit().putString(KEY_TREE, value).apply();
        Log.i(TAG, "adopted tree from intent: " + value);
    }

    private void clearSelection() {
        String saved = prefs.getString(KEY_TREE, null);
        if (saved != null) {
            try {
                getContentResolver().releasePersistableUriPermission(
                        Uri.parse(saved), Intent.FLAG_GRANT_READ_URI_PERMISSION);
            } catch (SecurityException e) {
                Log.w(TAG, "release permission failed", e);
            }
        }
        prefs.edit().remove(KEY_TREE).apply();
        post("已撤销目录授权。可重新选择目录，或使用本机导入数据。", Color.rgb(200, 210, 225));
    }

    private void showSavedSelection() {
        String saved = prefs.getString(KEY_TREE, null);
        DirScan local = scanLocalDir();
        StringBuilder text = new StringBuilder();
        boolean complete = local.missing.isEmpty() && !local.dats.isEmpty();
        if (complete) {
            text.append("本机已有导入数据：").append(localDataDirPath())
                    .append("\n数据包 ").append(local.dats.size()).append("/6，影片 ")
                    .append(local.vp6.size()).append(" 个；点“开始校验”直接读取本机数据。");
            post(text.toString(), Color.rgb(150, 210, 170));
            return;
        }
        if (saved != null) {
            text.append("已记住目录授权：").append(saved)
                    .append("\n点“开始校验”原地读取，或点“导入到本机”复制一份到私有目录。");
            post(text.toString(), Color.rgb(200, 210, 225));
            return;
        }
        post("尚未选择数据来源。三种方式：\n"
                + "1) “选择目录读取”：只读原目录，不复制；\n"
                + "2) “导入到本机”：复制到 " + localDataDirPath() + "；\n"
                + "3) “Wi-Fi 导入”：PC 浏览器打开应用显示的地址上传整个文件夹。",
                Color.rgb(200, 210, 225));
    }

    private List<Doc> children(String parentDocId) {
        String saved = prefs.getString(KEY_TREE, null);
        if (saved == null) return new ArrayList<>();
        Uri tree = Uri.parse(saved);
        Uri uri = DocumentsContract.buildChildDocumentsUriUsingTree(tree, parentDocId);
        List<Doc> out = new ArrayList<>();
        String[] projection = {
                DocumentsContract.Document.COLUMN_DOCUMENT_ID,
                DocumentsContract.Document.COLUMN_DISPLAY_NAME,
                DocumentsContract.Document.COLUMN_MIME_TYPE,
                DocumentsContract.Document.COLUMN_SIZE
        };
        Cursor cursor = null;
        try {
            cursor = getContentResolver().query(uri, projection, null, null, null);
            while (cursor != null && cursor.moveToNext()) {
                out.add(new Doc(cursor.getString(0), cursor.getString(1),
                        cursor.getString(2), cursor.isNull(3) ? -1 : cursor.getLong(3)));
            }
        } finally {
            if (cursor != null) cursor.close();
        }
        return out;
    }

    private Doc findChild(String parentDocId, String name) {
        for (Doc doc : children(parentDocId)) {
            if (doc.name != null && doc.name.equalsIgnoreCase(name)) return doc;
        }
        return null;
    }

    private int openFd(Doc doc) {
        String saved = prefs.getString(KEY_TREE, null);
        if (saved == null) return -1;
        Uri tree = Uri.parse(saved);
        Uri uri = DocumentsContract.buildDocumentUriUsingTree(tree, doc.id);
        ParcelFileDescriptor pfd = null;
        try {
            pfd = getContentResolver().openFileDescriptor(uri, "r");
            if (pfd == null) return -1;
            return pfd.detachFd();
        } catch (Exception e) {
            Log.w(TAG, "open failed for " + doc.name, e);
            return -1;
        } finally {
            if (pfd != null) {
                try {
                    pfd.close();
                } catch (Exception ignored) {
                }
            }
        }
    }

    private TreeScan scanTree() {
        TreeScan scan = new TreeScan();
        String saved = prefs.getString(KEY_TREE, null);
        if (saved == null) return scan;
        Uri tree = Uri.parse(saved);
        String treeId = DocumentsContract.getTreeDocumentId(tree);
        List<Doc> root = children(treeId);
        Map<String, Doc> byName = new HashMap<>();
        for (Doc doc : root) {
            if (doc.name != null) byName.put(doc.name.toUpperCase(Locale.ROOT), doc);
        }
        for (String name : EXPECTED_DATS) {
            Doc doc = byName.get(name);
            if (doc == null) scan.missing.add(name);
            else scan.dats.add(doc);
        }
        Doc movies = byName.get("MOVIES");
        if (movies != null && !movies.isDir()) movies = null;
        scan.hasMoviesDir = movies != null;
        Doc en = movies == null ? null : findChild(movies.id, "en");
        if (en != null && !en.isDir()) en = null;
        scan.hasEnDir = en != null;
        if (en != null) {
            for (Doc doc : children(en.id)) {
                if (doc.name == null) continue;
                if (doc.name.toLowerCase(Locale.ROOT).endsWith(".vp6")) scan.vp6.add(doc);
            }
        }
        return scan;
    }

    // --------------------------------------------------------- validation

    private void startLocalValidation() {
        if (busy) {
            toast("正在处理，请稍候。");
            return;
        }
        DirScan scan = scanLocalDir();
        if (scan.dats.isEmpty() && scan.vp6.isEmpty()) {
            post("本机还没有导入数据。可先“导入到本机”或用“Wi-Fi 导入”。",
                    Color.rgb(235, 190, 100));
            return;
        }
        busy = true;
        worker.execute(new Runnable() {
            @Override
            public void run() {
                try {
                    validateFromLocal();
                } catch (Throwable t) {
                    Log.e(TAG, "local validation failed", t);
                    post("本机数据校验失败：" + t.getClass().getSimpleName() + ": "
                            + String.valueOf(t.getMessage()), Color.rgb(235, 120, 120));
                } finally {
                    busy = false;
                }
            }
        });
    }

    private void startValidation() {
        if (busy) {
            toast("正在处理，请稍候。");
            return;
        }
        DirScan local = scanLocalDir();
        boolean localComplete = local.missing.isEmpty() && !local.dats.isEmpty();
        if (localComplete) {
            startLocalValidation();
            return;
        }
        if (prefs.getString(KEY_TREE, null) == null) {
            post("请先选择数据来源：选择目录、导入到本机，或 Wi-Fi 导入。",
                    Color.rgb(235, 190, 100));
            return;
        }
        busy = true;
        post("正在原地读取数据……（索引与影片文件头）", Color.rgb(200, 210, 225));
        worker.execute(new Runnable() {
            @Override
            public void run() {
                try {
                    validateFromSaf();
                } catch (SecurityException e) {
                    Log.w(TAG, "permission lost", e);
                    post("授权已失效（系统回收或被撤销），请重新选择数据目录。",
                            Color.rgb(235, 120, 120));
                } catch (Throwable t) {
                    Log.e(TAG, "validation failed", t);
                    post("校验失败：" + t.getClass().getSimpleName() + ": "
                            + String.valueOf(t.getMessage()), Color.rgb(235, 120, 120));
                } finally {
                    busy = false;
                }
            }
        });
    }

    private void validateFromLocal() {
        DirScan scan = scanLocalDir();
        List<File> files = new ArrayList<>();
        List<Integer> kinds = new ArrayList<>();
        for (File file : scan.dats) {
            files.add(file);
            kinds.add(0);
        }
        for (File file : scan.vp6) {
            files.add(file);
            kinds.add(1);
        }
        String[] names = new String[files.size()];
        int[] fds = new int[files.size()];
        int[] kindArray = new int[files.size()];
        int opened = 0;
        for (int i = 0; i < files.size(); i++) {
            File file = files.get(i);
            names[i] = file.getName();
            kindArray[i] = kinds.get(i);
            ParcelFileDescriptor pfd = null;
            try {
                pfd = ParcelFileDescriptor.open(file, ParcelFileDescriptor.MODE_READ_ONLY);
                fds[i] = pfd.detachFd();
            } catch (Exception e) {
                Log.w(TAG, "open failed for " + file.getName(), e);
                fds[i] = -1;
            } finally {
                if (pfd != null) {
                    try {
                        pfd.close();
                    } catch (Exception ignored) {
                    }
                }
            }
            if (fds[i] >= 0) opened++;
        }
        StringBuilder problems = new StringBuilder();
        if (!scan.missing.isEmpty()) {
            problems.append("缺少数据包：").append(joinNames(scan.missing)).append('\n');
        }
        if (!scan.hasMoviesDir) problems.append("缺少 movies 目录\n");
        else if (!scan.hasEnDir) problems.append("缺少 movies/en 目录\n");
        else if (scan.vp6.isEmpty()) problems.append("movies/en 中未找到 .vp6 文件\n");

        String reportPath = new File(getFilesDir(), "last_validation.json").getAbsolutePath();
        String text;
        try {
            text = nativeValidate(names, fds, kindArray, reportPath,
                    "file://" + localDataDirPath());
        } catch (Throwable t) {
            for (int fd : fds) {
                if (fd >= 0) {
                    try {
                        ParcelFileDescriptor.adoptFd(fd).close();
                    } catch (Exception ignored) {
                    }
                }
            }
            throw t;
        }
        showValidationResult(text, problems.toString(), opened, files.size(),
                scan.vp6.size(), scan.missing.size(), reportPath);
    }

    private void validateFromSaf() {
        TreeScan scan = scanTree();
        List<Doc> files = new ArrayList<>();
        List<Integer> kinds = new ArrayList<>();
        for (Doc doc : scan.dats) {
            files.add(doc);
            kinds.add(0);
        }
        for (Doc doc : scan.vp6) {
            files.add(doc);
            kinds.add(1);
        }
        String[] names = new String[files.size()];
        int[] fds = new int[files.size()];
        int[] kindArray = new int[files.size()];
        int opened = 0;
        for (int i = 0; i < files.size(); i++) {
            Doc doc = files.get(i);
            names[i] = doc.name;
            kindArray[i] = kinds.get(i);
            fds[i] = openFd(doc);
            if (fds[i] >= 0) opened++;
        }
        StringBuilder problems = new StringBuilder();
        if (!scan.missing.isEmpty()) {
            problems.append("缺少数据包：").append(joinNames(scan.missing)).append('\n');
        }
        if (!scan.hasMoviesDir) problems.append("缺少 movies 目录\n");
        else if (!scan.hasEnDir) problems.append("缺少 movies/en 目录\n");
        else if (scan.vp6.isEmpty()) problems.append("movies/en 中未找到 .vp6 文件\n");

        String reportPath = new File(getFilesDir(), "last_validation.json").getAbsolutePath();
        String text;
        try {
            text = nativeValidate(names, fds, kindArray, reportPath,
                    String.valueOf(prefs.getString(KEY_TREE, "")));
        } catch (Throwable t) {
            for (int fd : fds) {
                if (fd >= 0) {
                    try {
                        ParcelFileDescriptor.adoptFd(fd).close();
                    } catch (Exception ignored) {
                    }
                }
            }
            throw t;
        }
        showValidationResult(text, problems.toString(), opened, files.size(),
                scan.vp6.size(), scan.missing.size(), reportPath);
    }

    private void showValidationResult(String text, String problems, int opened,
                                      int total, int vp6Count, int missing,
                                      String reportPath) {
        AotResult aot = runAotChecks();
        StringBuilder shown = new StringBuilder();
        if (problems != null && problems.length() > 0) shown.append(problems).append('\n');
        shown.append(text);
        shown.append("\n--- AOT：原始 PC 代码 0x007423C0（资源名→BIGH 键）---\n");
        shown.append(aot.text);
        postResult(shown.toString());
        post(summarize(text, opened, total, missing, vp6Count)
                        + " AOT " + aot.passed + "/" + aot.total + " 名→键一致，"
                        + aot.resolved + " 项在数据包中定位到条目。",
                Color.rgb(150, 210, 170));
        Log.i(TAG, "aot checks: " + aot.text.replace('\n', ' '));
        Log.i(TAG, "report path: " + reportPath);
    }

    // ------------------------------------------------------------- import

    private void startImport() {
        if (busy) {
            toast("正在处理，请稍候。");
            return;
        }
        if (prefs.getString(KEY_TREE, null) == null) {
            post("导入需要先选择来源目录：点“选择目录读取”选中游戏数据文件夹。",
                    Color.rgb(235, 190, 100));
            pickDirectory();
            return;
        }
        TreeScan scan;
        try {
            scan = scanTree();
        } catch (SecurityException e) {
            post("目录授权已失效，请重新选择目录。", Color.rgb(235, 120, 120));
            return;
        }
        if (scan.missing.size() > 0 || scan.vp6.isEmpty()) {
            post("来源目录不完整：缺少 " + scan.missing.size() + " 个数据包"
                    + (scan.vp6.isEmpty() ? "，且没找到 movies/en/*.vp6" : "")
                    + "。请重新选择正确的文件夹。", Color.rgb(235, 190, 100));
            return;
        }
        long totalBytes = 0;
        for (Doc doc : scan.dats) totalBytes += Math.max(0, doc.size);
        for (Doc doc : scan.vp6) totalBytes += Math.max(0, doc.size);
        long free = freeBytes(localDataDir());
        if (free >= 0 && totalBytes > 0 && totalBytes > free - (256L * 1024 * 1024)) {
            post("空间不足：需要约 " + formatBytes(totalBytes) + "，可用 "
                    + formatBytes(free) + "。请清理空间或改用原地读取。",
                    Color.rgb(235, 120, 120));
            return;
        }
        final long expected = totalBytes;
        final TreeScan selection = scan;
        busy = true;
        cancelImport = false;
        worker.execute(new Runnable() {
            @Override
            public void run() {
                try {
                    importTree(selection, expected);
                } catch (SecurityException e) {
                    Log.w(TAG, "permission lost during import", e);
                    post("导入中断：目录授权已失效，请重新选择目录。",
                            Color.rgb(235, 120, 120));
                } catch (Throwable t) {
                    Log.e(TAG, "import failed", t);
                    post("导入失败：" + t.getClass().getSimpleName() + ": "
                            + String.valueOf(t.getMessage()), Color.rgb(235, 120, 120));
                } finally {
                    busy = false;
                }
            }
        });
    }

    private void importTree(TreeScan scan, long expectedBytes) throws Exception {
        File root = localDataDir();
        File movies = new File(root, "movies/en");
        if (!movies.isDirectory() && !movies.mkdirs()) {
            throw new IllegalStateException("cannot create " + movies);
        }
        List<Doc> docs = new ArrayList<>(scan.dats);
        docs.addAll(scan.vp6);
        long copied = 0;
        int done = 0;
        for (Doc doc : docs) {
            if (cancelImport) {
                post("导入已取消。", Color.rgb(235, 190, 100));
                return;
            }
            String relative = doc.name;
            if (scan.vp6.contains(doc)) relative = "movies/en/" + doc.name;
            File target = new File(root, relative);
            File parent = target.getParentFile();
            if (parent != null && !parent.isDirectory() && !parent.mkdirs()) {
                throw new IllegalStateException("cannot create " + parent);
            }
            copyDoc(doc, target);
            copied += target.length();
            done++;
            final int shownDone = done;
            final long shownBytes = copied;
            final int totalDocs = docs.size();
            ui.post(new Runnable() {
                @Override
                public void run() {
                    statusView.setTextColor(Color.rgb(200, 210, 225));
                    statusView.setText("正在导入到本机 " + shownDone + "/" + totalDocs
                            + "（" + formatBytes(shownBytes) + " / " + formatBytes(expectedBytes)
                            + "）…");
                }
            });
        }
        // Verify sizes for the DAT packs; movie count is verified by the reader.
        for (Doc doc : scan.dats) {
            File target = new File(root, doc.name);
            if (doc.size > 0 && target.length() != doc.size) {
                throw new IllegalStateException("size mismatch for " + doc.name);
            }
        }
        post("导入完成：" + docs.size() + " 个文件，共 " + formatBytes(copied)
                + "；开始校验本机数据。", Color.rgb(150, 210, 170));
        validateFromLocal();
    }

    private void copyDoc(Doc doc, File target) throws Exception {
        Uri tree = Uri.parse(String.valueOf(prefs.getString(KEY_TREE, "")));
        Uri uri = DocumentsContract.buildDocumentUriUsingTree(tree, doc.id);
        InputStream in = null;
        FileOutputStream out = null;
        try {
            in = getContentResolver().openInputStream(uri);
            if (in == null) throw new IllegalStateException("cannot open " + doc.name);
            out = new FileOutputStream(target);
            byte[] buffer = new byte[1 << 20];
            int read;
            while ((read = in.read(buffer)) > 0) out.write(buffer, 0, read);
            out.flush();
        } finally {
            if (out != null) out.close();
            if (in != null) in.close();
        }
    }

    private void confirmClearLocal() {
        if (!hasLocalData()) {
            post("本机没有可清理的数据。", Color.rgb(200, 210, 225));
            return;
        }
        new AlertDialog.Builder(this)
                .setTitle("清理本机数据")
                .setMessage("将删除 " + localDataDirPath()
                        + " 下导入的数据（不影响原目录和你选择的授权）。继续？")
                .setNegativeButton("取消", null)
                .setPositiveButton("删除", new DialogInterface.OnClickListener() {
                    @Override
                    public void onClick(DialogInterface dialog, int which) {
                        deleteRecursively(localDataDir());
                        post("已清理本机导入数据。", Color.rgb(200, 210, 225));
                    }
                })
                .show();
    }

    private void deleteRecursively(File file) {
        if (file == null || !file.exists()) return;
        File[] children = file.listFiles();
        if (children != null) {
            for (File child : children) deleteRecursively(child);
        }
        file.delete();
    }

    // ---------------------------------------------------------- Wi-Fi import

    private void toggleWifiImport() {
        if (wifiServer != null) {
            stopWifiImport();
            post("Wi-Fi 导入已停止。", Color.rgb(200, 210, 225));
            return;
        }
        try {
            wifiServer = new WifiImportServer(localDataDir(), WIFI_PORT, MAX_WIFI_BYTES,
                    new WifiImportServer.Listener() {
                        @Override
                        public void onState(final String text) {
                            Log.i(TAG, "wifi: " + text);
                            post(text, Color.rgb(200, 210, 225));
                        }

                        @Override
                        public void onUploaded(final String relative, final long bytes) {
                            Log.i(TAG, "wifi uploaded " + relative + " " + bytes);
                        }
                    });
            wifiServer.start();
            wifiButton.setText("停止 Wi-Fi");
            String url = wifiServer.url();
            post("Wi-Fi 导入已开启：\n在 PC 浏览器打开 " + url
                    + "\n选择包含 DS2DAT*.DAT 与 movies/en 的游戏文件夹并上传。\n"
                    + "（也可用 adb reverse tcp:" + WIFI_PORT + " tcp:" + WIFI_PORT
                    + " 后访问 http://127.0.0.1:" + WIFI_PORT + "/）",
                    Color.rgb(150, 210, 170));
        } catch (Throwable t) {
            Log.e(TAG, "wifi start failed", t);
            wifiServer = null;
            post("Wi-Fi 导入启动失败：" + t.getMessage(), Color.rgb(235, 120, 120));
        }
    }

    private void stopWifiImport() {
        if (wifiServer != null) {
            wifiServer.stop();
            wifiServer = null;
            wifiButton.setText("Wi-Fi 导入");
        }
    }

    // --------------------------------------------------------- AOT checks

    private AotResult runAotChecks() {
        AotResult result = new AotResult();
        StringBuilder text = new StringBuilder();
        try (BufferedReader reader = new BufferedReader(new InputStreamReader(
                getAssets().open("aot_vectors.txt"), "UTF-8"))) {
            String line;
            while ((line = reader.readLine()) != null) {
                line = line.trim();
                if (line.isEmpty() || line.startsWith("#")) continue;
                int eq = line.lastIndexOf('=');
                if (eq <= 0) continue;
                String name = line.substring(0, eq);
                String expected = line.substring(eq + 1).trim();
                int got = nativeAotHash(name);
                String gotHex = String.format(Locale.ROOT, "0x%08x", got);
                boolean ok = gotHex.equalsIgnoreCase(expected);
                result.total++;
                if (ok) result.passed++;
                String resolved = nativeAotResolve(name);
                int hitCount = -1;
                String[] parts = resolved.split("\\|");
                if (parts.length >= 3) {
                    try {
                        hitCount = Integer.parseInt(parts[2]);
                    } catch (NumberFormatException ignored) {
                    }
                }
                if (hitCount > 0) result.resolved++;
                text.append(String.format(Locale.ROOT, "AOT|%s|%s|%s|hits=%d|%s\n",
                        name, gotHex, ok ? "ok" : "MISMATCH", hitCount,
                        parts.length >= 4 ? parts[3] : "-"));
            }
        } catch (Exception e) {
            Log.e(TAG, "AOT vector assets failed", e);
            text.append("AOT|error|").append(e.getClass().getSimpleName())
                    .append('|').append(String.valueOf(e.getMessage())).append('\n');
        }
        text.append("AOT_INFO|").append(nativeAotInfo()).append('\n');
        text.append(String.format(Locale.ROOT, "AOT_TOTAL|vectors=%d|passed=%d|resolved=%d\n",
                result.total, result.passed, result.resolved));
        result.text = text.toString();
        return result;
    }

    private String summarize(String text, int opened, int total, int missing, int vp6Count) {
        int packOk = 0, packTotal = 0, vp6Ok = 0, vp6Total = 0;
        long entries = 0, dup = 0;
        for (String line : text.split("\n")) {
            if (line.startsWith("PACK|")) {
                packTotal++;
                String[] parts = line.split("\\|");
                if (parts.length > 2 && "ok".equals(parts[2])) packOk++;
            } else if (line.startsWith("VP6|")) {
                vp6Total++;
                String[] parts = line.split("\\|");
                if (parts.length > 2 && "ok".equals(parts[2])) vp6Ok++;
            } else if (line.startsWith("TOTAL|")) {
                for (String field : line.split("\\|")) {
                    int eq = field.indexOf('=');
                    if (eq <= 0) continue;
                    String key = field.substring(0, eq);
                    String value = field.substring(eq + 1);
                    try {
                        if ("entries".equals(key)) entries = Long.parseLong(value);
                        if ("dup_excess".equals(key)) dup = Long.parseLong(value);
                    } catch (NumberFormatException ignored) {
                    }
                }
            }
        }
        return String.format(Locale.ROOT,
                "校验完成：数据包 %d/%d 可读，影片 %d/%d 文件头正常，索引 %d 条，重键 %d 条"
                        + "（按包号+序号区分）；文件句柄 %d/%d，缺失 %d，报告已写入私有目录。",
                packOk, packTotal, vp6Ok, vp6Total, entries, dup, opened, total, missing);
    }

    private static String joinNames(List<String> names) {
        StringBuilder sb = new StringBuilder();
        for (String name : names) {
            if (sb.length() > 0) sb.append(", ");
            sb.append(name);
        }
        return sb.toString();
    }

    // ------------------------------------------------------------ native

    private static native String nativeValidate(String[] names, int[] fds,
                                                int[] kinds, String jsonPath,
                                                String gameDir);

    private static native int nativeAotHash(String name);

    private static native String nativeAotResolve(String name);

    private static native String nativeAotInfo();
}
