package io.github.ds2port;

import android.app.Activity;
import android.content.ActivityNotFoundException;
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
import java.io.InputStreamReader;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * Internal Android candidate for Dead Space 2.
 *
 * The APK never ships game data. The user grants read access to the folder that
 * holds the original DS2DAT*.DAT packs and movies/en/*.vp6 through the Storage
 * Access Framework; the native core then reads those files by file descriptor
 * and pread through JNI. Everything else (logs, reports) stays in app-private
 * storage.
 */
public class MainActivity extends Activity {
    private static final String TAG = "DS2Port";
    private static final int REQUEST_TREE = 1001;
    private static final String KEY_TREE = "tree_uri";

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
    private Button validateButton;
    private Button clearButton;
    private SharedPreferences prefs;
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private final Handler ui = new Handler(Looper.getMainLooper());
    private volatile boolean busy = false;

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
        super.onDestroy();
        worker.shutdownNow();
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
        subtitle.setText("读取你手机上原有的 PC 数据包（DS2DAT*.DAT 与 movies/en），"
                + "不复制、不解包、不上传。");
        subtitle.setTextColor(Color.rgb(170, 178, 190));
        subtitle.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        subtitle.setPadding(0, dp(6), 0, dp(14));
        root.addView(subtitle);

        statusView = new TextView(this);
        statusView.setTextColor(Color.rgb(200, 210, 225));
        statusView.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        statusView.setPadding(0, 0, 0, dp(12));
        root.addView(statusView);

        LinearLayout buttons = new LinearLayout(this);
        buttons.setOrientation(LinearLayout.HORIZONTAL);
        buttons.setGravity(Gravity.START);

        pickButton = new Button(this);
        pickButton.setText("选择数据目录");
        pickButton.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                pickDirectory();
            }
        });
        buttons.addView(pickButton, new LinearLayout.LayoutParams(0,
                ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

        validateButton = new Button(this);
        validateButton.setText("开始校验");
        validateButton.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                startValidation();
            }
        });
        buttons.addView(validateButton, new LinearLayout.LayoutParams(0,
                ViewGroup.LayoutParams.WRAP_CONTENT, 1f));

        clearButton = new Button(this);
        clearButton.setText("撤销授权");
        clearButton.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                clearSelection();
            }
        });
        buttons.addView(clearButton, new LinearLayout.LayoutParams(0,
                ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        root.addView(buttons);

        resultView = new TextView(this);
        resultView.setTextColor(Color.rgb(150, 210, 170));
        resultView.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11);
        resultView.setTypeface(Typeface.MONOSPACE);
        resultView.setTextIsSelectable(true);
        resultView.setPadding(0, dp(14), 0, dp(10));
        root.addView(resultView);

        TextView footer = new TextView(this);
        footer.setText("说明：本版本只读取并校验原始数据，尚未运行游戏逻辑；"
                + "报告写入应用私有目录 last_validation.json。无网络权限。");
        footer.setTextColor(Color.rgb(140, 146, 158));
        footer.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11);
        root.addView(footer);

        ScrollView scroll = new ScrollView(this);
        scroll.setBackgroundColor(Color.rgb(18, 20, 24));
        scroll.addView(root);
        return scroll;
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

    // ------------------------------------------------------- tree access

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

    private void pickDirectory() {        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE);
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
        postResult("");
        post("已撤销授权。请重新选择存放 DS2DAT*.DAT 的目录。", Color.rgb(200, 210, 225));
    }

    private void showSavedSelection() {
        String saved = prefs.getString(KEY_TREE, null);
        if (saved == null) {
            post("尚未选择数据目录。点“选择数据目录”，选中 DS2DAT0.DAT 所在的文件夹。",
                    Color.rgb(200, 210, 225));
            return;
        }
        post("已记住目录：" + saved + "\n点“开始校验”读取真实索引与影片文件头。",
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

    // --------------------------------------------------------- validation

    private void startValidation() {
        if (busy) {
            toast("正在校验，请稍候。");
            return;
        }
        if (prefs.getString(KEY_TREE, null) == null) {
            post("请先选择数据目录。", Color.rgb(235, 190, 100));
            return;
        }
        busy = true;
        post("正在读取真实数据……（首次读取 6 个数据包索引与 63 个影片文件头）",
                Color.rgb(200, 210, 225));
        worker.execute(new Runnable() {
            @Override
            public void run() {
                try {
                    validateNow();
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

    private void validateNow() {
        String saved = prefs.getString(KEY_TREE, null);
        if (saved == null) return;
        Uri tree = Uri.parse(saved);
        String treeId = DocumentsContract.getTreeDocumentId(tree);
        List<Doc> root = children(treeId);

        Map<String, Doc> byName = new HashMap<>();
        for (Doc doc : root) {
            if (doc.name != null) byName.put(doc.name.toUpperCase(Locale.ROOT), doc);
        }

        List<Doc> dats = new ArrayList<>();
        List<String> missing = new ArrayList<>();
        for (String name : EXPECTED_DATS) {
            Doc doc = byName.get(name);
            if (doc == null) {
                missing.add(name);
            } else {
                dats.add(doc);
            }
        }

        Doc movies = byName.get("MOVIES");
        Doc movieDir = movies;
        if (movieDir != null && !movieDir.isDir()) movieDir = null;
        Doc en = movieDir == null ? null : findChild(movieDir.id, "en");
        if (en != null && !en.isDir()) en = null;

        List<Doc> vp6 = new ArrayList<>();
        int hidden = 0;
        if (en != null) {
            for (Doc doc : children(en.id)) {
                if (doc.name == null) continue;
                String lower = doc.name.toLowerCase(Locale.ROOT);
                if (lower.endsWith(".vp6")) {
                    vp6.add(doc);
                } else {
                    hidden++;
                }
            }
        }

        StringBuilder problems = new StringBuilder();
        if (missing.size() > 0) {
            problems.append("缺少数据包：").append(joinNames(missing)).append('\n');
        }
        if (movies == null) {
            problems.append("缺少 movies 目录\n");
        } else if (en == null) {
            problems.append("缺少 movies/en 目录\n");
        } else if (vp6.isEmpty()) {
            problems.append("movies/en 中未找到 .vp6 文件\n");
        }

        List<Doc> files = new ArrayList<>();
        List<Integer> kinds = new ArrayList<>();
        for (Doc doc : dats) {
            files.add(doc);
            kinds.add(0);
        }
        for (Doc doc : vp6) {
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

        String reportPath = new File(getFilesDir(), "last_validation.json").getAbsolutePath();
        String text;
        try {
            text = nativeValidate(names, fds, kindArray, reportPath, tree.toString());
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

        StringBuilder shown = new StringBuilder();
        if (problems.length() > 0) shown.append(problems).append('\n');
        shown.append(text);
        AotResult aot = runAotChecks();
        shown.append("\n--- AOT：原始 PC 代码 0x007423C0（资源名→BIGH 键）---\n");
        shown.append(aot.text);
        postResult(shown.toString());
        post(summarize(text, opened, files.size(), missing.size(), vp6.size())
                        + " AOT " + aot.passed + "/" + aot.total + " 名→键一致，"
                        + aot.resolved + " 项在你选择的数据包中定位到条目。",
                Color.rgb(150, 210, 170));
        Log.i(TAG, "aot checks: " + aot.text.replace('\n', ' '));
        Log.i(TAG, "report path: " + reportPath);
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

    private static String joinNames(List<String> names) {        StringBuilder sb = new StringBuilder();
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
