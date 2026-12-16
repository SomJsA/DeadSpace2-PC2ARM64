package io.github.ds2port;

import android.content.Context;
import java.io.File;

/** Use the selected installation and optionally mount Addons above its data files. */
final class GameFiles {
    static final String ORIGINAL = "original_only";
    static final String EXTRAS = "use_addons";
    static File find(Context ctx, boolean original) {
        File root = ctx.getExternalFilesDir(null);
        if (root == null) return null;
        File imported = new File(root, "DS2");
        if (!original && ContentPacks.complete(imported)) return imported;
        File game = new File(root, "game");
        return ContentPacks.complete(game) ? game : null;
    }
    static File addons(File base, boolean use) {
        File dir = new File(base.getParentFile(), "Addons");
        return use && dir.isDirectory() ? dir : null;
    }
}
