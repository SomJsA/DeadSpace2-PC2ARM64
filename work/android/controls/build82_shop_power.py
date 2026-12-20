"""Build R62 with guarded quick purchase and tolerant power sampling."""

import json
from pathlib import Path
import shutil
import sys

import build77_touch_state as controls


ROOT = controls.ROOT
BASE = ROOT / "work/build/d81/t2"
OUT = ROOT / "work/build/d82"
HERE = Path(__file__).resolve().parent
VERSION = "0.2.62"
APK = f"SomJs-DS2-Android-arm64-{VERSION}.apk"
PARENT = "R61/SomJs-DS2-Android-arm64-0.2.61.apk"
PIN = "82a09d81fed7e4c65033a66c5f330f12fdb713690bdaa908b2bf6f9e95087dbe"


def power(source):
    source = controls.v.change(source, "    private void checkBattery(Intent state, boolean startup) {", '''    private static boolean validBattery(int value, int scale) {
        return scale > 0 && value >= 0 && value <= scale;
    }

    private static String batteryStopReason(int value, int scale, int temp) {
        if (temp >= 450) return "hot_battery";
        if (validBattery(value, scale) && value * 100L <= scale * 5L) return "low_battery";
        return null;
    }

    private void checkBattery(Intent state, boolean startup) {''')
    source = controls.v.change(source, '        if (startup) Log.i("DS2Power", "preflight level="',
        '''        if (!validBattery(value, scale)) {
            BatteryManager manager = owner.getSystemService(BatteryManager.class);
            long capacity = manager == null ? -1 : manager.getLongProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY);
            if (capacity >= 0 && capacity <= 100) {
                value = (int)capacity;
                scale = 100;
            } else if (startup) {
                Log.i("DS2Power", "battery level unavailable; waiting for a valid sample");
            }
        }
        if (startup) Log.i("DS2Power", "preflight level="''')
    return controls.v.change(source, '''        if (value < 0 || scale <= 0 || value * 100L <= scale * 5L || temp >= 450) {
            stop("battery level=" + value + "/" + scale + " temp_dC=" + temp + " preflight=" + startup);
        }''', '''        String reason = batteryStopReason(value, scale, temp);
        if (reason != null) {
            stop("battery level=" + value + "/" + scale + " temp_dC=" + temp +
                    " reason=" + reason + " preflight=" + startup);
        }''')


def source(dst):
    shutil.copytree(BASE / "src", dst)
    for name in ("SomPad.java", "SomDirect.java"):
        shutil.copyfile(HERE / name, dst / name)
    main = dst / "MainActivity.java"
    text = main.read_text(encoding="utf-8")
    old = "Android   ·   0.2.61"
    assert text.count(old) == 2
    main.write_text(text.replace(old, "Android   ·   " + VERSION), encoding="utf-8", newline="\n")
    guard = dst / "GamePower.java"
    guard.write_text(power(guard.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")


def build(label):
    stage = OUT / "r61-input"
    stage.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(BASE / "AndroidManifest.xml", stage / "AndroidManifest.xml")
    meta = json.loads((BASE / "package.json").read_text(encoding="utf-8"))
    assert meta["sha256"] == PIN
    meta["apk"] = PARENT
    (stage / "package.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    controls.run = controls.v.run
    controls.v.run = controls.build_tool
    controls.assemble(label, stage, OUT, PIN, VERSION, 64, source, False, application_id="com.somjs.ds2.android")
    out = OUT / label
    shutil.copyfile(out / f"DS2Game-arm64-{VERSION}.apk", out / APK)


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "t1")
