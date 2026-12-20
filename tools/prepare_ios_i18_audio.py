"""Stage an I17-based iOS candidate with hardware-period AudioQueue buffers."""

import json
import plistlib
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from prepare_ios_i13 import BUILD, sha
from prepare_ios_mrt_ab import replace


PARENT = BUILD / "i17/i17-game-menu-context.zip"
AUDIO_PARENT = BUILD / "i15/i15-flare-audio.zip"
OUTPUT = BUILD / "i18/i18-audio-period.zip"

PERIOD = r'''enum { AudioMixRate=48000, AudioMinimumFrames=480, AudioMaximumFrames=2048 };
static _Atomic unsigned sink_frames=1024;

/* Choose a whole hardware period, or a small multiple for short periods.
 * Use the source PCM rate even when the active route resamples the output. */
static unsigned audio_period_frames(double seconds) {
    double samples=seconds*AudioMixRate;
    if(!(samples>=128.0 && samples<=8192.0)) return 1024;
    unsigned frames=(unsigned)(samples+0.5);
    while(frames<AudioMinimumFrames) frames*=2;
    return frames>AudioMaximumFrames ? AudioMaximumFrames : frames;
}

unsigned void_audio_output_target(void) {
    return 2*atomic_load_explicit(&sink_frames,memory_order_relaxed);
}
'''


def audio_source(source):
    source = replace(source, "static _Atomic int refillError;\n", "static _Atomic int refillError;\n\n" + PERIOD)
    for before, after in (
        ("    uint32_t got=pcm_read(&audio,pcm,480);", """    uint32_t frames=atomic_load_explicit(&sink_frames,memory_order_relaxed);
    if(frames>buf->mAudioDataBytesCapacity/4) frames=buf->mAudioDataBytesCapacity/4;
    uint32_t got=pcm_read(&audio,pcm,frames);"""),
        ("if(got<480) atomic_fetch_add", "if(got<frames) atomic_fetch_add"),
        ("if(got<480 && atomic_load", "if(got<frames && atomic_load"),
        ("atomic_fetch_add(&missingFramesAfterSignal,480-got);",
         "atomic_fetch_add(&missingFramesAfterSignal,frames-got);"),
        ("    buf->mAudioDataByteSize=480*4;", "    buf->mAudioDataByteSize=frames*4;"),
        ("    AudioStreamBasicDescription fmt={.mSampleRate=48000,", """    AVAudioSession *session=AVAudioSession.sharedInstance;
    uint32_t frames=audio_period_frames(session.IOBufferDuration);
    atomic_store_explicit(&sink_frames,frames,memory_order_relaxed);
    AudioStreamBasicDescription fmt={.mSampleRate=AudioMixRate,"""),
        ("AudioQueueAllocateBuffer(output,480*4,&b)", "AudioQueueAllocateBuffer(output,frames*4,&b)"),
        ("memset(b->mAudioData,0,480*4);", "memset(b->mAudioData,0,frames*4);"),
        ("b->mAudioDataByteSize=480*4;", "b->mAudioDataByteSize=frames*4;"),
        ("    report(\"output-ready\");", """    ios_trace("[DSaudio-period] frames=%u fifoTarget=%u buffers=3 hardwareMs=%.3f latencyMs=%.3f routeHz=%.0f",
              frames,void_audio_output_target(),session.IOBufferDuration*1000.0,
              session.outputLatency*1000.0,session.sampleRate);
    report("output-ready");"""),
    ):
        source = replace(source, before, after)
    return source


def mixer_source(source):
    source = replace(source, "#define MIX_QUEUE_TARGET (2 * MIX_CHUNK)",
                     "extern unsigned void_audio_output_target(void);")
    return replace(source, "queued < MIX_QUEUE_TARGET", "(unsigned)queued < void_audio_output_target()")


def version(source):
    return source.replace("I17", "I18").replace("0.2.38", "0.2.39").replace(
        "<key>CFBundleVersion</key>\n\t<string>20</string>",
        "<key>CFBundleVersion</key>\n\t<string>21</string>")


def stage():
    old = json.loads((BUILD / "i15/mac-out/host-objects-sha256.json").read_text(encoding="utf-8"))
    actual = json.loads((BUILD / "i17/mac-out/host-obj-sha256.json").read_text(encoding="utf-8"))
    for name in ("ios_audio.m", "dsound.c"):
        assert actual[name]["after"] == old[name]["after_sha256"], name

    payload, manifest = {}, {}
    for path, edits in (
        (PARENT, ((name, version) for name in ("ios/Info.plist", "ios/ios_main.m", "ios/DS2Preferences.m", "ios/build_ipa.py"))),
        (AUDIO_PARENT, (("ios/ios_audio.m", audio_source), ("ios/host/dsound.c", mixer_source))),
    ):
        with ZipFile(path) as archive:
            pinned = json.loads(archive.read("manifest.json"))
            for name, edit in edits:
                before = archive.read(name)
                assert sha(before) == pinned[name]["after"], name
                after = edit(before.decode()).encode()
                assert before != after, name
                payload[name] = after
                manifest[name] = {"before": sha(before), "after": sha(after)}

    info = plistlib.loads(payload["ios/Info.plist"])
    assert info["CFBundleVersion"] == "21" and info["CFBundleShortVersionString"] == "0.2.39"
    assert info["CFBundleIdentifier"] == "com.somjs.ds2.ios.lc"
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(OUTPUT, "w") as package:
        for name, data in {"manifest.json": (json.dumps(manifest, indent=2) + "\n").encode(), **payload}.items():
            package.writestr(ZipInfo(name), data, ZIP_DEFLATED)
    print(OUTPUT, sha(OUTPUT.read_bytes()), OUTPUT.stat().st_size)


if __name__ == "__main__":
    stage()
