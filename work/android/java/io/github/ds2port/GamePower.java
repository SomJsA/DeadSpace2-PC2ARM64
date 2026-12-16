package io.github.ds2port;

import android.app.Activity;
import android.app.KeyguardManager;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.os.BatteryManager;
import android.os.PowerManager;
import android.os.Process;
import android.os.SystemClock;
import android.util.Log;

import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

/** Enforce power limits before loading libds2 and throughout the game session. */
final class GamePower extends BroadcastReceiver {
    private final Activity owner;
    private final PowerManager power;
    private final KeyguardManager lock;
    private final ScheduledExecutorService timer = Executors.newSingleThreadScheduledExecutor();
    private volatile long pausedAt, lockedAt;

    GamePower(Activity activity) {
        owner = activity;
        power = activity.getSystemService(PowerManager.class);
        lock = activity.getSystemService(KeyguardManager.class);
    }

    private boolean locked() {
        return !power.isInteractive() || lock.isDeviceLocked();
    }

    private void checkBattery(Intent state, boolean startup) {
        int value = state == null ? -1 : state.getIntExtra(BatteryManager.EXTRA_LEVEL, -1);
        int scale = state == null ? -1 : state.getIntExtra(BatteryManager.EXTRA_SCALE, -1);
        int temp = state == null ? -1 : state.getIntExtra(BatteryManager.EXTRA_TEMPERATURE, -1);
        if (startup) Log.i("DS2Power", "preflight level=" + value + "/" + scale + " temp_dC=" + temp);
        // Only debug builds can request an unsafe sample. Neither case can
        // relax the real power limits or change the device battery state.
        if (startup && (owner.getApplicationInfo().flags &
                android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE) != 0) {
            String test = owner.getIntent().getStringExtra("ds2.test.power");
            if ("low".equals(test)) {
                Log.i("DS2Power", "test sample 5 percent");
                value = 5;
                scale = 100;
            } else if ("hot".equals(test)) {
                Log.i("DS2Power", "test sample 45 C");
                temp = 450;
            }
        }
        if (value < 0 || scale <= 0 || value * 100L <= scale * 5L || temp >= 450) {
            stop("battery level=" + value + "/" + scale + " temp_dC=" + temp + " preflight=" + startup);
        }
    }

    void start() {
        IntentFilter filter = new IntentFilter(Intent.ACTION_BATTERY_CHANGED);
        filter.addAction(Intent.ACTION_SCREEN_OFF);
        Intent state = owner.registerReceiver(this, filter);
        checkBattery(state, true);
        if (locked()) stop("locked at start");
        timer.scheduleAtFixedRate(this::checkTimeout, 250, 250, TimeUnit.MILLISECONDS);
    }

    @Override public void onReceive(Context context, Intent intent) {
        if (Intent.ACTION_BATTERY_CHANGED.equals(intent.getAction())) checkBattery(intent, false);
        if (Intent.ACTION_SCREEN_OFF.equals(intent.getAction())) lockedAt = SystemClock.elapsedRealtime();
    }

    void pause() { pausedAt = SystemClock.elapsedRealtime(); }
    void resume() {
        pausedAt = 0;
        if (!locked()) lockedAt = 0;
    }

    private void checkTimeout() {
        long now = SystemClock.elapsedRealtime();
        if (locked()) {
            if (lockedAt == 0) lockedAt = now;
            if (now - lockedAt >= 5000) stop("screen off or locked");
        } else {
            lockedAt = 0;
        }
        long background = pausedAt;
        if (background != 0 && now - background >= 30000) stop("background");
    }

    void close() {
        timer.shutdownNow();
        owner.unregisterReceiver(this);
    }

    void stop(String why) {
        Log.w("DS2Power", "stop " + why + " pid=" + Process.myPid());
        // Before killing the process, let ActivityTaskManager consume the
        // launch request. Otherwise Android continually retries the top task.
        if (!owner.isFinishing() && !owner.isDestroyed()) {
            if (owner.isTaskRoot()) owner.finishAndRemoveTask();
            else owner.finishAffinity();
        }
        // The guest owns detached native threads. Finishing the Activity alone leaves them alive.
        Process.killProcess(Process.myPid());
        System.exit(0);
    }
}
