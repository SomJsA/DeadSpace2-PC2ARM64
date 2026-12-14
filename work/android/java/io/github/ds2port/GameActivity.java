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
 * the guest on the GLES renderer.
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

    @Override
    public boolean dispatchKeyEvent(KeyEvent event) {
        Log.i(TAG, "key " + event.getKeyCode() + " " + event.getAction());
        return super.dispatchKeyEvent(event);
    }
}
