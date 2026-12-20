"""Stage native resolution defaults and iOS thermal pacing on the verified I13 build."""

import json
import plistlib
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from prepare_ios_i13 import BUILD, ROOT, sha
from prepare_ios_mrt_ab import replace

MAIN = "ios/ios_main.m"
GL = "ios/host/d3d9_gl.c"
PREFS = "ios/DS2Preferences.m"
SETTINGS = ("ds2-settings.json", "ds2-settings.en.json")
PARENT = BUILD / "i13"
OUTPUT = BUILD / "i14" / "i14-native-thermal.zip"

POWER_POLICY = r'''
typedef NS_ENUM(int, DS2PowerStop) {
    DS2PowerStopNone, DS2PowerStopBattery, DS2PowerStopThermal,
};

typedef struct {
    float battery;
    NSProcessInfoThermalState thermal;
} DS2PowerSample;

static DS2PowerStop power_stop(DS2PowerSample sample) {
    if (sample.battery >= 0 && sample.battery <= .05f) return DS2PowerStopBattery;
    if (sample.thermal >= NSProcessInfoThermalStateCritical) return DS2PowerStopThermal;
    return DS2PowerStopNone;
}

static unsigned thermal_fps(DS2PowerSample sample) {
    return sample.thermal == NSProcessInfoThermalStateSerious ? 20 : 0;
}

static DS2PowerSample sample_power(void) {
    UIDevice *device = UIDevice.currentDevice;
    float battery = device.batteryLevel;
    if (!isfinite(battery) || battery < 0 || battery > 1) battery = -1;
    UIDeviceBatteryState state = device.batteryState;
    BOOL external = state == UIDeviceBatteryStateCharging || state == UIDeviceBatteryStateFull;
    void_power_android_snapshot(external, 1, battery < 0 ? -1 : (int)lroundf(battery * 100), 100, external ? 2 : 3);
    return (DS2PowerSample){battery, NSProcessInfo.processInfo.thermalState};
}

static const char *power_reason(DS2PowerStop stop) {
    switch (stop) {
        case DS2PowerStopBattery: return "low_battery";
        case DS2PowerStopThermal: return "thermal_critical";
        default: return "none";
    }
}

static NSString *power_message(DS2PowerStop stop, BOOL running) {
    if (stop == DS2PowerStopBattery)
        return running ? DS2Text(@"电量已降至 5% 或以下，游戏已停止。", @"Battery is at 5% or lower. The game has stopped.") :
                         DS2Text(@"电量为 5% 或以下，充电后可启动游戏。", @"Battery is at 5% or lower. Charge the device before starting.");
    return running ? DS2Text(@"iOS 报告危急热状态，游戏已停止。", @"iOS reported critical thermal pressure. The game has stopped.") :
                     DS2Text(@"iOS 报告危急热状态，请等设备冷却后再启动。", @"iOS reports critical thermal pressure. Let the device cool before starting.");
}
'''

POWER_METHODS = r'''-(void)applyThermalLimit:(DS2PowerSample)sample preflight:(BOOL)preflight{
    unsigned limit=thermal_fps(sample);
    if(preflight||_thermalLimit!=limit){
        _thermalLimit=limit;
        ios_display_set_thermal_limit(limit);
        ios_trace("[power] %s thermal=%ld battery=%.03f cap=%u",preflight?"preflight":"update",
            (long)sample.thermal,sample.battery,limit);
    }
}
-(void)power:(NSNotification *)note{
    // Install pacing and change UIKit state on the main queue.
    if(!NSThread.isMainThread){
        dispatch_async(dispatch_get_main_queue(),^{[self power:note];});
        return;
    }
    if(!_playing)return;
    DS2PowerSample sample=sample_power();
    DS2PowerStop stop=power_stop(sample);
    if(stop!=DS2PowerStopNone){
        _powerStop=stop;
        ios_trace("[power] stop reason=%s thermal=%ld battery=%.03f",
            power_reason(stop),(long)sample.thermal,sample.battery);
        [self didFinish:75];
        return;
    }
    [self applyThermalLimit:sample preflight:NO];
}
'''


def patch_main(source):
    source = replace(source, "extern void DS2ArchiveDiagnostics(NSURL *data);",
                     "extern void ios_display_set_thermal_limit(unsigned fps);\nextern void DS2ArchiveDiagnostics(NSURL *data);")
    source = replace(source, "@interface DS2Launcher:UIViewController<UIDocumentPickerDelegate>",
                     POWER_POLICY + "\n@interface DS2Launcher:UIViewController<UIDocumentPickerDelegate>")
    source = replace(source, "    int _exitCode;\n",
                     "    int _exitCode;\n    DS2PowerStop _powerStop;\n    unsigned _thermalLimit;\n")
    begin = source.index("-(NSString *)powerIssue{")
    end = source.index("-(void)start{", begin)
    source = source[:begin] + POWER_METHODS + source[end:]
    source = replace(source, '''    NSString *reason=[self powerIssue];
    if(reason){_summary.text=reason;return;}
    if(_launched||!_active||_ended)return;
''', '''    if(_launched||!_active||_ended)return;
    DS2PowerSample sample=sample_power();
    DS2PowerStop stop=power_stop(sample);
    if(stop!=DS2PowerStopNone){
        ios_trace("[power] blocked reason=%s thermal=%ld battery=%.03f",
            power_reason(stop),(long)sample.thermal,sample.battery);
        _summary.text=power_message(stop,NO);
        return;
    }
    [self applyThermalLimit:sample preflight:YES];
''')
    source = replace(source, '''    _summary.text=code==75?DS2Text(@"电量过低或设备过热，已停止运行",@"Game stopped due to low battery or high temperature."):code?''',
                     '''    if(_powerStop!=DS2PowerStopNone){_summary.text=power_message(_powerStop,YES);return;}
    _summary.text=code?''')
    source = replace(source, "DS2 I13 launch", "DS2 I14 launch")
    return source.replace("I13 LC   ·   0.2.34", "I14 LC   ·   0.2.35").replace("I13     ·     0.2.34", "I14     ·     0.2.35")


def patch_gl(source):
    source = replace(source, "static float frame_limit = 60.0f;", """static float frame_limit = 60.0f;
static _Atomic unsigned thermal_frame_limit;
void ios_display_set_thermal_limit(unsigned fps)
{
    atomic_store_explicit(&thermal_frame_limit, fps, memory_order_relaxed);
}""")
    return replace(source, "    float fps = frame_limit;\n", """    float fps = frame_limit;
    unsigned thermal = atomic_load_explicit(&thermal_frame_limit, memory_order_relaxed);
    if (thermal && fps > (float)thermal) fps = (float)thermal;
""")


def patch_settings(raw):
    content = raw.decode("utf-8")
    segments = content.split('      "id": "resolution",')
    assert len(segments) == 2
    resolution, rest = segments[1].split('      "id": "fps",', 1)
    updated = replace(resolution, '      "default": 720,', '      "default": 0,')
    data = ('      "id": "resolution",'.join((segments[0], updated)) + '      "id": "fps",' + rest).encode("utf-8")
    old = json.loads(raw)
    row = next(item for item in old["items"] if item["id"] == "resolution")
    assert row["default"] == 720 and 0 in row["values"]
    row["default"] = 0
    assert json.loads(data) == old
    return data


def prepare():
    changes = {}
    with ZipFile(PARENT / "i13-controls-mrt.zip") as original:
        proof = json.loads(original.read("manifest.json"))
        edits = {
            MAIN: patch_main, GL: patch_gl,
            PREFS: lambda s: replace(s, "0.2.34 · I13", "0.2.35 · I14"),
            "ios/build_ipa.py": lambda s: replace(replace(s, "arm64-iOS-0.2.34-I13", "arm64-iOS-0.2.35-I14"),
                                                        "SomJs-DS2-iOS-I13", "SomJs-DS2-iOS-I14"),
            "ios/Info.plist": lambda s: replace(replace(s, "<string>0.2.34</string>", "<string>0.2.35</string>"),
                                                      "<key>CFBundleVersion</key>\n\t<string>16</string>",
                                                      "<key>CFBundleVersion</key>\n\t<string>17</string>"),
        }
        for name, edit in edits.items():
            before = original.read(name)
            assert sha(before) == proof[name]["after"], name
            after = edit(before.decode("utf-8")).encode("utf-8")
            assert before != after
            changes[name] = (before, after)
    with ZipFile(ROOT / "deliverables/IOS-I13/SomJs-DS2-arm64-iOS-0.2.34-I13-LC.ipa") as ipa:
        for name in SETTINGS:
            before = ipa.read("Payload/DS2Game.app/" + name)
            changes["ios/" + name] = (before, patch_settings(before))
    info = plistlib.loads(changes["ios/Info.plist"][1])
    assert info["CFBundleIdentifier"] == "com.somjs.ds2.ios.lc"
    assert info["CFBundleVersion"] == "17" and info["CFBundleShortVersionString"] == "0.2.35"
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(OUTPUT, "w") as archive:
        manifest = {name: {"before": sha(before), "after": sha(after)}
                    for name, (before, after) in changes.items()}
        archive.writestr(ZipInfo("manifest.json"), json.dumps(manifest, indent=2) + "\n", ZIP_DEFLATED)
        for name, (_, data) in changes.items():
            archive.writestr(ZipInfo(name), data, ZIP_DEFLATED)
    print(OUTPUT, sha(OUTPUT.read_bytes()), len(changes))


if __name__ == "__main__":
    prepare()
