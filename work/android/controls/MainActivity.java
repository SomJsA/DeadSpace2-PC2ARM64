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

    private static final String[] EXPECTED_DATS = ContentPacks.BASE;
    private android.widget.CheckBox originalOnly, useAddons;

    static {
        System.loadLibrary("ds2core");
    }

    private TextView statusView;
    private TextView resultView;
    private final Diagnostics logPicker=new Diagnostics();
    private Button diagnosticsButton;
    private Button pickButton;
    private Button importButton;
    private Button wifiButton;
    private Button localButton;
    private Button validateButton;
    private Button clearDataButton;
    private Button clearButton;
    private SharedPreferences prefs;
    private LauncherSettings settings;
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
        File base;
        final List<File> dats = new ArrayList<>();
        final List<File> vp6 = new ArrayList<>();
        final List<String> missing = new ArrayList<>();
        boolean hasMoviesDir;
        boolean hasEnDir;
    }

    private static final class TreeScan {
        Doc marker;
        final List<Doc> dats = new ArrayList<>();
        final List<Doc> vp6 = new ArrayList<>();
        final List<String> missing = new ArrayList<>();
        boolean hasMoviesDir;
        boolean hasEnDir;
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        UiLang.configure(this);
        prefs = getSharedPreferences("ds2port", MODE_PRIVATE);
        adoptIntentTree();
        settings=new LauncherSettings(this);
        View front=buildUi();
        setContentView(front);
        LauncherSettings.safeArea(getWindow(),front);
        showSavedSelection();
        worker.execute(new Runnable() {
            @Override
            public void run() {
                AotResult aot = runAotChecks();
                Log.i(TAG, "startup aot: " + aot.text.replace('\n', ' '));
                postResult(aot.passed==aot.total?"启动自检通过   ·   "+aot.passed+"/"+aot.total:aot.text);
            }
        });
        new android.os.Handler(getMainLooper()).postDelayed(() -> {
            try {
                String current=getPackageManager().getPackageInfo(getPackageName(),0).versionName;
                LauncherGitHub.automatic(this,current);
            } catch (Exception ignored) { /* update checks never block launcher startup */ }
        },1500);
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
        root.setBackgroundColor(Color.rgb(9, 21, 28));

        LinearLayout titleRow = new LinearLayout(this);
        titleRow.setOrientation(LinearLayout.HORIZONTAL);
        titleRow.setGravity(Gravity.CENTER_VERTICAL);
        TextView title = new TextView(this);
        title.setText("DeadSpace2Port   ·   R0.9.2");
        title.setTextColor(Color.WHITE);
        title.setTextSize(TypedValue.COMPLEX_UNIT_SP, 20);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        titleRow.addView(title, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1));
        Button language = addButton(titleRow, UiLang.languageButton(), () -> {
            UiLang.toggle(this);
            recreate();
        });
        language.setContentDescription(UiLang.t("切换到英文", "Switch to Chinese"));
        root.addView(titleRow);

        TextView subtitle = new TextView(this);
        subtitle.setText(UiLang.t("ARM64  ·  启动时应用设置", "ARM64  ·  Launcher settings applied at game start"));
        subtitle.setTextColor(Color.rgb(170, 178, 190));
        subtitle.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        subtitle.setPadding(0, dp(6), 0, dp(14));
        root.addView(subtitle);

        LinearLayout playRow = new LinearLayout(this);
        addButton(playRow, UiLang.t("启动游戏", "Launch game"), () -> {
            if (!diagnosticsButton.isEnabled()) {toast("请等待日志导出完成");return;}
            if (busy) { toast("请先等待本轮文件操作结束"); return; }
            if (wifiServer != null) { toast("请先停止 Wi-Fi 导入"); return; }
            File base = selectedBase();
            if (base == null) {
                toast("请先导入完整本体，或切换数据来源");
                return;
            }
            try {
                ContentPacks.inspect(base, selectedAddons(base));
            } catch (java.io.IOException e) {
                post(e.getMessage() + "\n可取消勾选独立补丁，或切回原目录。", Color.rgb(235, 150, 130));
                return;
            }
            startActivity(new Intent(this, GameActivity.class)
                    .putExtra(UiLang.EXTRA_ENGLISH,UiLang.english())
                    .putExtra(GameFiles.ORIGINAL, originalOnly.isChecked())
                    .putExtra(GameFiles.EXTRAS, useAddons.isChecked()));
        });
        root.addView(playRow);
        settings.addTo(root,this::showSavedSelection);
        LinearLayout savedGames = new LinearLayout(this);
        addButton(savedGames, UiLang.t("存档管理", "Save manager"), () -> {
            if (busy || wifiServer!=null || !diagnosticsButton.isEnabled()) {
                toast("请先完成文件操作或停止 Wi-Fi 导入");return;
            }
            startActivity(new Intent(this,SaveScreen.class));
        });
        root.addView(savedGames);

        originalOnly = new android.widget.CheckBox(this);
        originalOnly.setText(UiLang.t("只用原目录 files/game，停用独立补丁", "Use original files/game only, disable Addons"));
        originalOnly.setTextColor(Color.WHITE);
        originalOnly.setChecked(prefs.getBoolean(GameFiles.ORIGINAL, false) && GameFiles.find(this, true) != null);
        originalOnly.setVisibility(GameFiles.find(this, true) == null ? View.GONE : View.VISIBLE);
        root.addView(originalOnly);
        useAddons = new android.widget.CheckBox(this);
        useAddons.setText(UiLang.t("加载独立补丁 files/Addons", "Load Addons patch files/Addons"));
        useAddons.setTextColor(Color.WHITE);
        useAddons.setChecked(prefs.getBoolean(GameFiles.EXTRAS, true));
        useAddons.setEnabled(!originalOnly.isChecked());
        root.addView(useAddons);
        originalOnly.setOnCheckedChangeListener((v, checked) -> {
            prefs.edit().putBoolean(GameFiles.ORIGINAL, checked).apply();
            useAddons.setEnabled(!checked);
            showSavedSelection();
        });
        useAddons.setOnCheckedChangeListener((v, checked) -> {
            prefs.edit().putBoolean(GameFiles.EXTRAS, checked).apply();
            showSavedSelection();
        });

        statusView = new TextView(this);
        statusView.setTextColor(Color.rgb(200, 210, 225));
        statusView.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        statusView.setPadding(0, 0, 0, dp(12));
        root.addView(statusView);

        LinearLayout row1 = new LinearLayout(this);
        row1.setOrientation(LinearLayout.HORIZONTAL);
        pickButton = addButton(row1, UiLang.t("选择目录读取", "Read original folder"), new Runnable() {
            @Override
            public void run() {
                pickDirectory();
            }
        });
        importButton = addButton(row1, UiLang.t("导入到本机", "Import to device"), new Runnable() {
            @Override
            public void run() {
                chooseImport(false);
            }
        });
        wifiButton = addButton(row1, UiLang.t("Wi-Fi 导入", "Wi-Fi import"), new Runnable() {
            @Override
            public void run() {
                if (wifiServer == null) chooseImport(true);
                else { stopWifiImport(); showSavedSelection(); }
            }
        });
        root.addView(row1);

        LinearLayout row2 = new LinearLayout(this);
        row2.setOrientation(LinearLayout.HORIZONTAL);
        localButton = addButton(row2, UiLang.t("外读本机数据", "Read device data"), new Runnable() {
            @Override
            public void run() {
                startLocalValidation();
            }
        });
        validateButton = addButton(row2, UiLang.t("开始校验", "Validate"), new Runnable() {
            @Override
            public void run() {
                startValidation();
            }
        });
        clearDataButton = addButton(row2, UiLang.t("清理本机", "Clear device data"), new Runnable() {
            @Override
            public void run() {
                confirmClearLocal();
            }
        });
        root.addView(row2);

        LinearLayout row3 = new LinearLayout(this);
        row3.setOrientation(LinearLayout.HORIZONTAL);
        clearButton = addButton(row3, UiLang.t("撤销目录授权", "Revoke folder access"), new Runnable() {
            @Override
            public void run() {
                clearSelection();
            }
        });
        forgetWifi=addButton(row3,UiLang.t("清除断点","Clear checkpoint"),this::forgetIncomplete);
        forgetWifi.setVisibility(View.GONE);
        root.addView(row3);

        LinearLayout diagnostics = new LinearLayout(this);
        diagnosticsButton=addButton(diagnostics,UiLang.t("导出诊断包（含 clflush 计数）","Export diagnostics (with clflush counters)"),()->{
            if (busy || wifiServer!=null) {toast("请先完成文件操作或停止 Wi-Fi 导入");return;}
            logPicker.ask(this,diagnosticsButton,worker);
        });
        root.addView(diagnostics);

        resultView = new TextView(this);
        resultView.setTextColor(Color.rgb(150, 210, 170));
        resultView.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11);
        resultView.setTypeface(Typeface.MONOSPACE);
        resultView.setTextIsSelectable(true);
        resultView.setPadding(0, dp(14), 0, dp(10));
        root.addView(resultView);

        TextView footer = new TextView(this);
        footer.setText(UiLang.t("· 选择目录后可原地校验。启动游戏前请导入数据。\n"
                + "· 本机导入目录：" + localDataDirPath() + "\n"
                + "· Wi-Fi 导入：PC 浏览器打开应用显示的地址，选择游戏文件夹上传\n"
                + "完整导入写入 files/DS2。独立补丁只读取 0、2、3 号包和 MarkerPatch.ini。\n"
                + "传输中断后，重新开启同一导入模式，选择原文件夹即可续传。", "· Select a folder to validate in place. Import data before launching.\n"
                + "· Device import folder: " + localDataDirPath() + "\n"
                + "· Wi-Fi import: open the address shown by the app in a PC browser and upload the game folder.\n"
                + "Full import writes to files/DS2. Addons reads packages 0, 2 and 3 plus MarkerPatch.ini.\n"
                + "If a transfer stops, reopen the same import mode and select the original folder to resume."));
        footer.setTextColor(Color.rgb(140, 146, 158));
        footer.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11);
        root.addView(footer);

        ScrollView scroll = new ScrollView(this);
        scroll.setBackgroundColor(Color.rgb(9, 21, 28));
        scroll.addView(root);
        return scroll;
    }

    private Button addButton(LinearLayout row, String text, final Runnable action) {
        Button button = new Button(this);
        button.setText(text);
        boolean play="启动游戏".equals(text)||"Launch game".equals(text);
        button.setAllCaps(false);
        button.setTextSize(play?17:13);
        button.setMinimumWidth(0);button.setMinWidth(0);
        button.setPadding(dp(5),dp(7),dp(5),dp(7));
        button.setTextColor(play?0xff07202a:(("清理本机".equals(text)||"Clear device data".equals(text))?0xffffb29b:0xffc7e1eb));
        android.graphics.drawable.GradientDrawable bg=new android.graphics.drawable.GradientDrawable();
        bg.setColor(play?0xff70e1e6:0xff132833);bg.setCornerRadius(dp(10));button.setBackground(bg);
        if(play)button.setTypeface(Typeface.DEFAULT_BOLD);
        button.setOnClickListener(new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                action.run();
            }
        });
        LinearLayout.LayoutParams layout=new LinearLayout.LayoutParams(0,ViewGroup.LayoutParams.WRAP_CONTENT,1f);
        if(row.getChildCount()>0)layout.leftMargin=dp(6);
        if(!play)layout.topMargin=dp(6);
        row.addView(button,layout);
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
        return scanData(localDataDir(), null);
    }

    private DirScan scanActiveDir() {
        boolean original = prefs.getBoolean(GameFiles.ORIGINAL, false);
        File dir = GameFiles.find(this, original);
        return dir == null ? scanLocalDir() : scanData(dir,
                GameFiles.addons(dir, !original && prefs.getBoolean(GameFiles.EXTRAS, true)));
    }

    private DirScan scanData(File dir, File extra) {
        DirScan scan = new DirScan();
        scan.base = dir;
        if (!dir.isDirectory()) return scan;
        for (String name : EXPECTED_DATS) {
            File file = ContentPacks.pick(dir, extra, name);
            if (file.isFile() && file.length() > 0) scan.dats.add(file);
            else scan.missing.add(name);
        }
        for (String name : ContentPacks.OPTIONAL) {
            File file = ContentPacks.pick(dir, extra, name);
            if (file.isFile()) scan.dats.add(file);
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
        if(requestCode==Diagnostics.CREATE) {
            logPicker.finishPicker(this,diagnosticsButton,worker,
                    resultCode==RESULT_OK && data!=null ? data.getData() : null);
            return;
        }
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
        if(wifiServer!=null)return;
        String saved = prefs.getString(KEY_TREE, null);
        DirScan local = scanLocalDir();
        StringBuilder text = new StringBuilder();
        File playable = selectedBase();
        if (playable != null) {
            File extra = selectedAddons(playable);
            try {
                ContentPacks packs = ContentPacks.inspect(playable, extra);
                settings.patch(packs);
                post("可启动 · " + playable.getName() + (extra == null ? "" : " + Addons")
                        + "\n" + packs.describe(), Color.rgb(150, 210, 170));
            } catch (java.io.IOException e) {
                post("数据检查未通过\n" + e.getMessage() + "\n请关闭独立补丁或切回原目录。", Color.rgb(235, 150, 130));
            }
            return;
        }
        boolean complete = local.missing.isEmpty() && !local.dats.isEmpty();
        if (complete) {
            text.append("游戏数据尚不完整，请检查 movies/en 目录和 DAT 文件大小。\n").append(localDataDirPath())
                    .append("\n数据包 ").append(local.dats.size()).append(" 个，影片 ")
                    .append(local.vp6.size()).append(" 个；点“开始校验”检查本机数据。");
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
                + "1) 选择原目录可直接校验。\n"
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
            if (doc == null || doc.isDir()) scan.missing.add(name);
            else scan.dats.add(doc);
        }
        for (String name : ContentPacks.OPTIONAL) {
            Doc doc = byName.get(name);
            if (doc != null && !doc.isDir()) scan.dats.add(doc);
        }
        Doc ini = byName.get(ContentPacks.INI.toUpperCase(Locale.ROOT));
        if (ini != null && !ini.isDir()) scan.marker = ini;
        Doc movies = byName.get("MOVIES");
        if (movies != null && !movies.isDir()) movies = null;
        scan.hasMoviesDir = movies != null;
        Doc en = movies == null ? null : findChild(movies.id, "en");
        if (en != null && !en.isDir()) en = null;
        scan.hasEnDir = en != null;
        if (en != null) {
            for (Doc doc : children(en.id)) {
                if (doc.name == null) continue;
                if (!doc.isDir() && ContentPacks.canonical("movies/en/" + doc.name, false) != null) scan.vp6.add(doc);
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
        DirScan scan = scanActiveDir();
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
        DirScan local = scanActiveDir();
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
        DirScan scan = scanActiveDir();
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
                    "file://" + scan.base.getAbsolutePath());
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

    private File selectedBase() {
        return GameFiles.find(this, originalOnly.isChecked());
    }

    private File selectedAddons(File base) {
        return GameFiles.addons(base, !originalOnly.isChecked() && useAddons.isChecked());
    }

    private void chooseImport(boolean wifi) {
        if (busy || wifiServer != null) { toast("请先结束当前导入或校验"); return; }
        File installed = GameFiles.find(this, false);
        if (installed == null) { beginImport(wifi, null); return; }
        new AlertDialog.Builder(this)
                .setTitle("选择导入内容")
                .setMessage("仅补丁会复用 " + installed.getName() + " 本体和影片，只复制 0、2、3 号包与 MarkerPatch.ini。"
                        + "\n完整导入会复制所有游戏数据。导入成功后，旧目标目录会保留为备份。")
                .setPositiveButton("仅补丁", (d, w) -> beginImport(wifi, installed))
                .setNeutralButton("完整导入", (d, w) -> beginImport(wifi, null))
                .setNegativeButton("取消", null).show();
    }

    private File targetDir(File base) {
        return base == null ? localDataDir() : new File(base.getParentFile(), "Addons");
    }

    private void beginImport(boolean wifi, File base) {
        if (wifi) startWifiImport(base);
        else startImport(base);
    }

    private void imported(File base, String summary) {
        ui.post(() -> {
            originalOnly.setChecked(false);
            useAddons.setChecked(base != null);
            post("导入完成 · " + targetDir(base).getName() + "\n" + summary, Color.rgb(150, 210, 170));
        });
    }

    private void startImport(File base) {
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
        if (base != null) {
            scan.dats.removeIf(doc -> ContentPacks.canonical(doc.name, true) == null);
            scan.vp6.clear();
            if (scan.dats.isEmpty() && scan.marker == null) {
                toast("未找到补丁数据或配置");
                return;
            }
        } else if (scan.missing.size() > 0 || scan.vp6.isEmpty()) {
            post("来源目录不完整：缺少 " + scan.missing.size() + " 个数据包"
                    + (scan.vp6.isEmpty() ? "，且没找到 movies/en/*.vp6" : "")
                    + "。请重新选择正确的文件夹。", Color.rgb(235, 190, 100));
            return;
        }
        long totalBytes = scan.marker == null ? 0 : Math.max(0, scan.marker.size);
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
                    importTree(selection, expected, base);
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

    private void importTree(TreeScan scan, long expectedBytes, File base) throws Exception {
        List<Doc> docs = new ArrayList<>(scan.dats);
        if (scan.marker != null) docs.add(scan.marker);
        docs.addAll(scan.vp6);
        Uri tree = Uri.parse(String.valueOf(prefs.getString(KEY_TREE, "")));
        long copied = 0;
        int done = 0;
        try (DataImport batch = new DataImport(targetDir(base), base)) {
            for (Doc doc : docs) {
                if (cancelImport) { post("已取消导入", Color.rgb(235, 190, 100)); return; }
                String relative = scan.vp6.contains(doc) ? "movies/en/" + doc.name : doc.name;
                Uri uri = DocumentsContract.buildDocumentUriUsingTree(tree, doc.id);
                try (InputStream in = getContentResolver().openInputStream(uri)) {
                    copied += batch.copy(relative, in, doc.size);
                }
                post("正在导入 " + (++done) + "/" + docs.size() + " · "
                        + formatBytes(copied) + " / " + formatBytes(expectedBytes), Color.rgb(200, 210, 225));
            }
            imported(base, batch.publish());
        }
    }

    private void confirmClearLocal() {
        if (busy || wifiServer != null) { toast("请先结束当前操作"); return; }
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

    private final Runnable refreshWifi=new Runnable(){
        public void run(){
            WifiImportServer active=wifiServer;
            if(active==null)return;
            String mode=wifiPatch?"仅补丁":"完整导入";
            String msg=mode+"  ·  在电脑浏览器打开\n"+active.url()+"\n"+active.status();
            if(!msg.contentEquals(statusView.getText())){
                statusView.setTextColor(Color.rgb(169,228,222));
                statusView.setText(msg);
            }
            forgetWifi.setVisibility(active.hasProgress()?View.VISIBLE:View.GONE);
            ui.postDelayed(this,500);
        }
    };
    private android.widget.Button forgetWifi;
    private boolean wifiPatch;
    private void forgetIncomplete(){
        final WifiImportServer current=wifiServer;
        if(current==null||!current.hasProgress()||busy)return;
        new AlertDialog.Builder(this)
            .setTitle("清除"+(wifiPatch?"补丁":"本体")+"导入断点？")
            .setMessage("请先在电脑端暂停。只删除这次 Wi-Fi 导入的未完成副本。已安装的数据和存档保留。")
            .setNegativeButton("取消",null)
            .setPositiveButton("清除断点",(dialog,which)->{
                if(wifiServer!=current||busy)return;
                busy=true;
                worker.execute(()->{
                    try{current.clearProgress();}
                    catch(java.io.IOException error){ui.post(()->toast(error.getMessage()));}
                    finally{ui.post(()->{busy=false;});}
                });
            }).show();
    }
    private void importControls(boolean enabled){
        for(Button x:new Button[]{pickButton,importButton,localButton,validateButton,clearDataButton,clearButton}){
            x.setEnabled(enabled);x.setAlpha(enabled?1f:.4f);
        }
        originalOnly.setEnabled(enabled);
        useAddons.setEnabled(enabled&&!originalOnly.isChecked());
        statusView.setTextIsSelectable(!enabled);
    }
    private void startWifiImport(File base){
        if(busy||wifiServer!=null)return;
        try(java.io.InputStream input=getAssets().open("ds2-wifi.html");
            java.io.ByteArrayOutputStream bytes=new java.io.ByteArrayOutputStream()){
            byte[] data=new byte[8192];
            for(int n;(n=input.read(data))>0;)bytes.write(data,0,n);
            wifiPatch=base!=null;
            wifiServer=new WifiImportServer(targetDir(base),base,WIFI_PORT,MAX_WIFI_BYTES,
                  bytes.toString("UTF-8"),message->imported(base,message));
            wifiServer.start();
            importControls(false);
            wifiButton.setText("停止 Wi-Fi");
            refreshWifi.run();
        }catch(Throwable error){
            stopWifiImport();
            post("Wi-Fi 导入启动失败："+error.getMessage(),Color.rgb(235,150,130));
        }
    }
    private void stopWifiImport(){
        ui.removeCallbacks(refreshWifi);
        if(wifiServer!=null){
            wifiServer.stop();
            wifiServer=null;
            wifiButton.setText("Wi-Fi 导入");
            forgetWifi.setVisibility(View.GONE);
            importControls(true);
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
