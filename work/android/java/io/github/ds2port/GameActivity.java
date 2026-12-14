package io.github.ds2port;

import android.app.Activity;
import android.os.Bundle;
import android.system.Os;
import android.util.Log;
import android.view.KeyEvent;
import android.view.Surface;
import android.view.SurfaceHolder;
import android.view.SurfaceView;
import android.view.View;
import android.view.WindowManager;

/**
 * Bring-up activity for the statically recompiled Dead Space 2: loads libds2.so (the Win32 host,
 * the lifted game and MojoShader), points the host's game mount at the player's folder and starts
 * the guest on the GLES renderer. Hardware / adb key events are forwarded to the host's virtual
 * keyboard as Windows virtual-key codes.
 */
public final class GameActivity extends Activity implements SurfaceHolder.Callback {
    private static final String TAG = "DS2Port";

    static {
        System.loadLibrary("ds2");
    }

    private SurfaceView surfaceView;
    private boolean started;

    private native void nativeSurface(Surface surface);
    private native int nativeStart(String data, String renderer, boolean fixedSeed,
                                   int width, int height, int executionMode);
    private native void nativePause(boolean pause);
    private native int nativeStatus();
    private native void nativeKey(int vk, boolean down);
    private native void nativeButton(boolean down);
    private native boolean nativePointer(float x, float y, boolean relative);

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        getWindow().setFlags(WindowManager.LayoutParams.FLAG_FULLSCREEN,
                WindowManager.LayoutParams.FLAG_FULLSCREEN);
        try {
            PortCrypto.init(new java.io.File(getFilesDir(), "identity"));
        } catch (Exception error) {
            Log.w(TAG, "PortCrypto.init: " + error);
        }
        final String gameDir = new java.io.File(getExternalFilesDir(null), "game").getAbsolutePath();
        try {
            Os.setenv("PORT_PART_GAME", gameDir, true);
        } catch (Exception error) {
            Log.w(TAG, "PORT_PART_GAME: " + error);
        }
        // The host's EXT_buffer_storage ring upload path drops this game's dynamic vertex
        // streams (all scene/text draws yielded GL_ANY_SAMPLES_PASSED = 0, page black).
        // The plain staging upload path renders correctly; keep ring disabled unless the
        // caller already chose a value.
        try {
            Os.setenv("VOID_NO_RING", "1", false);
        } catch (Exception error) {
            Log.w(TAG, "VOID_NO_RING: " + error);
        }
        // nativeStart() reads <data>/env.txt as KEY=VALUE lines before the GL renderer starts.
        // Make the staging-upload choice durable even if Os.setenv is not visible to the host.
        try {
            java.io.File envFile = new java.io.File(getExternalFilesDir(null), "env.txt");
            String existing = "";
            if (envFile.exists()) {
                byte[] raw = java.nio.file.Files.readAllBytes(envFile.toPath());
                existing = new String(raw, java.nio.charset.StandardCharsets.UTF_8);
            }
            if (!existing.contains("VOID_NO_RING")) {
                String updated = existing + (existing.isEmpty() || existing.endsWith("\n") ? "" : "\n") + "VOID_NO_RING=1\n";
                java.nio.file.Files.write(envFile.toPath(), updated.getBytes(java.nio.charset.StandardCharsets.UTF_8));
            }
        } catch (Exception error) {
            Log.w(TAG, "env.txt: " + error);
        }
        Log.i(TAG, "game folder " + gameDir);
        surfaceView = new SurfaceView(this);
        surfaceView.getHolder().addCallback(this);
        setContentView(surfaceView);
        hideSystemUi();
    }

    private void hideSystemUi() {
        View decor = getWindow().getDecorView();
        decor.setSystemUiVisibility(View.SYSTEM_UI_FLAG_FULLSCREEN
                | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
                | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
                | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
    }

    @Override
    public void surfaceCreated(SurfaceHolder holder) {
        Log.i(TAG, "surface created " + holder.getSurfaceFrame().width() + "x"
                + holder.getSurfaceFrame().height());
        nativeSurface(holder.getSurface());
        startGuest(holder);
    }

    private void startGuest(SurfaceHolder holder) {
        if (started) return;
        started = true;
        int width = Math.max(holder.getSurfaceFrame().width(), 1280);
        int height = Math.max(holder.getSurfaceFrame().height(), 720);
        String data = getExternalFilesDir(null).getAbsolutePath();
        Log.i(TAG, "nativeStart data=" + data + " renderer=gles " + width + "x" + height);
        int result = nativeStart(data, "gles", false, width, height, 1);
        Log.i(TAG, "nativeStart returned " + result + " status=" + nativeStatus());
    }

    @Override
    public void surfaceChanged(SurfaceHolder holder, int format, int width, int height) {
        nativeSurface(holder.getSurface());
    }

    @Override
    public void surfaceDestroyed(SurfaceHolder holder) {
    }

    @Override
    protected void onPause() {
        super.onPause();
        nativePause(true);
    }

    @Override
    protected void onResume() {
        super.onResume();
        nativePause(false);
    }

    /** Android key code to Windows virtual-key code. */
    private static int toVirtualKey(int keyCode) {
        switch (keyCode) {
            case KeyEvent.KEYCODE_ENTER:
            case KeyEvent.KEYCODE_DPAD_CENTER:
            case KeyEvent.KEYCODE_NUMPAD_ENTER: return 0x0D;
            case KeyEvent.KEYCODE_SPACE: return 0x20;
            case KeyEvent.KEYCODE_BACK:
            case KeyEvent.KEYCODE_ESCAPE: return 0x1B;
            case KeyEvent.KEYCODE_TAB: return 0x09;
            case KeyEvent.KEYCODE_DEL: return 0x08;
            case KeyEvent.KEYCODE_FORWARD_DEL: return 0x2E;
            case KeyEvent.KEYCODE_DPAD_LEFT: return 0x25;
            case KeyEvent.KEYCODE_DPAD_UP: return 0x26;
            case KeyEvent.KEYCODE_DPAD_RIGHT: return 0x27;
            case KeyEvent.KEYCODE_DPAD_DOWN: return 0x28;
            case KeyEvent.KEYCODE_SHIFT_LEFT:
            case KeyEvent.KEYCODE_SHIFT_RIGHT: return 0x10;
            case KeyEvent.KEYCODE_CTRL_LEFT:
            case KeyEvent.KEYCODE_CTRL_RIGHT: return 0x11;
            case KeyEvent.KEYCODE_ALT_LEFT:
            case KeyEvent.KEYCODE_ALT_RIGHT: return 0x12;
            case KeyEvent.KEYCODE_COMMA: return 0xBC;
            case KeyEvent.KEYCODE_PERIOD: return 0xBE;
            case KeyEvent.KEYCODE_MINUS: return 0xBD;
            case KeyEvent.KEYCODE_EQUALS: return 0xBB;
            default:
                break;
        }
        if (keyCode >= KeyEvent.KEYCODE_A && keyCode <= KeyEvent.KEYCODE_Z) {
            return 0x41 + (keyCode - KeyEvent.KEYCODE_A);
        }
        if (keyCode >= KeyEvent.KEYCODE_0 && keyCode <= KeyEvent.KEYCODE_9) {
            return 0x30 + (keyCode - KeyEvent.KEYCODE_0);
        }
        if (keyCode >= KeyEvent.KEYCODE_F1 && keyCode <= KeyEvent.KEYCODE_F12) {
            return 0x70 + (keyCode - KeyEvent.KEYCODE_F1);
        }
        return 0;
    }

    @Override
    public boolean dispatchKeyEvent(KeyEvent event) {
        int vk = toVirtualKey(event.getKeyCode());
        int action = event.getAction();
        if (vk != 0 && (action == KeyEvent.ACTION_DOWN || action == KeyEvent.ACTION_UP)) {
            nativeKey(vk, action == KeyEvent.ACTION_DOWN);
            Log.i(TAG, "key " + event.getKeyCode() + " -> vk " + vk + " " + action);
        }
        return true;
    }
}
