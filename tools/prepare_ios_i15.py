"""Stage an iPhoneOS candidate for flare visibility resolves and DirectSound streaming."""

import json
import plistlib
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from prepare_ios_i13 import BUILD, ROOT, sha
from prepare_ios_mrt_ab import replace

PARENT = BUILD / "i14" / "i14-native-thermal.zip"
RECEIPT = BUILD / "i15/i14-source"
OUTPUT = BUILD / "i15/i15-flare-audio.zip"
FLARE = ROOT / "work/ios/controls/diagnostics/ios_flare_resolve.inc"
AUDIO = ROOT / "work/ios/controls/diagnostics/ios_audio_probe.inc"

COMMIT_PCM = r'''/* The guest can update a locked region in several writes. The mixer reads
 * only PCM committed through Unlock, with both ranges copied at once. */
static int pcm_region(const dsbuf_t *b, uint32_t address, uint32_t bytes)
{
    if (!bytes) return 1;
    if (!b->committed || address < b->data) return 0;
    uint32_t offset = address - b->data;
    return offset <= b->size && bytes <= b->size - offset;
}

static int publish_pcm(dsbuf_t *b, uint32_t first, uint32_t first_len, uint32_t second, uint32_t second_len)
{
    if (!pcm_region(b, first, first_len) || !pcm_region(b, second, second_len)) return 0;
    if (first_len) memcpy(b->committed + (first - b->data), GPTR(first), first_len);
    if (second_len) memcpy(b->committed + (second - b->data), GPTR(second), second_len);
    return 1;
}

static int allocate_pcm(dsbuf_t *b)
{
    if (!b->size) return 1;
    b->data = void_galloc(b->size);
    if (!b->data) return 0;
    b->committed = malloc(b->size);
    if (!b->committed) {
        void_gfree(b->data);
        b->data = 0;
        return 0;
    }
    return 1;
}
'''


def patch_dsound(source):
    source = replace(source, " * Secondary buffers live in guest memory (Lock returns pointers into them).\n",
                     " * Lock exposes guest staging memory. Unlock commits the samples read by the mixer.\n")
    source = replace(source, "    uint32_t data, size;            /* guest PCM */",
                     "    uint32_t data, size;            /* guest PCM staging */\n"
                     "    uint8_t *committed;             /* playback PCM, protected by mix_lock */")
    source = replace(source, "/* Read one sample (as float, channel c) of buffer b at byte position pos. */",
                     COMMIT_PCM + "\n/* Read one channel of a committed sample. */")
    source = replace(source, '''    if (offset + b->bits / 8 > b->size) return 0.0f;
    if (b->bits == 16) return (float)(int16_t)MEM16(b->data + offset) / 32768.0f;
    return ((float)MEM8(b->data + offset) - 128.0f) / 128.0f;''',
                     '''    if (!b->committed || offset + b->bits / 8 > b->size) return 0.0f;
    if (b->bits == 16) {
        int16_t sample;
        memcpy(&sample, b->committed + offset, sizeof sample);
        return (float)sample / 32768.0f;
    }
    return ((float)b->committed[offset] - 128.0f) / 128.0f;''')
    source = replace(source, "    if (b->data) void_gfree(b->data);\n    free(b);",
                     "    if (b->data) void_gfree(b->data);\n    free(b->committed);\n    free(b);")
    source = replace(source, '''COM_METHOD(dsb, Unlock, 5)
{
    if (dstrace && (ARG(2) || ARG(4))) {
        dsbuf_t *b = BUFF;
        struct timespec now;''',
                     '''COM_METHOD(dsb, Unlock, 5)
{
    dsbuf_t *b = BUFF;
    pthread_mutex_lock(&mix_lock);
    int ok = publish_pcm(b, ARG(1), ARG(2), ARG(3), ARG(4));
    if (ok && dstrace && (ARG(2) || ARG(4))) {
        struct timespec now;''')
    source = replace(source, '''        pthread_mutex_lock(&mix_lock);
        ++b->unlocks;
        if (b->playing) ++b->live_unlocks;
        if (elapsed > b->max_refill_ns) b->max_refill_ns = elapsed;
        pthread_mutex_unlock(&mix_lock);
    }
    return DS_OK;
}
COM_METHOD(dsb, Restore''',
                     '''        ++b->unlocks;
        if (b->playing) ++b->live_unlocks;
        if (elapsed > b->max_refill_ns) b->max_refill_ns = elapsed;
    }
    pthread_mutex_unlock(&mix_lock);
    return ok ? DS_OK : DSERR_INVALIDPARAM;
}
COM_METHOD(dsb, Restore''')
    source = replace(source, "    b->flags = flags;\n    b->primary",
                     "    if (!b) return 0x8007000Eu;\n    b->flags = flags;\n    b->primary")
    source = replace(source, '''        b->size = bytes - bytes % b->block;
        b->data = void_galloc(b->size);''',
                     '''        b->size = bytes - bytes % b->block;
        if (!b->size) { free(b); return DSERR_INVALIDPARAM; }
        if (!allocate_pcm(b)) { free(b); return 0x8007000Eu; }
        memset(b->committed, b->bits == 8 ? 0x80 : 0, b->size);
        memcpy(GPTR(b->data), b->committed, b->size);''')
    source = replace(source, '''    *b = *src;
    memset(&b->com, 0, sizeof b->com);''',
                     '''    if (!b) return 0x8007000Eu;
    pthread_mutex_lock(&mix_lock);
    *b = *src;
    pthread_mutex_unlock(&mix_lock);
    b->data = 0;
    b->committed = NULL;
    memset(&b->com, 0, sizeof b->com);''')
    return replace(source, '''    /* A duplicate shares the PCM in D3D; copy it so lifetimes stay simple. */
    b->data = void_galloc(src->size);
    memcpy(GPTR(b->data), GPTR(src->data), src->size);''',
                   '''    /* Take an independent copy of the published PCM, preserving the port's per-buffer ownership. */
    if (!allocate_pcm(b)) { free(b); return 0x8007000Eu; }
    if (b->size) {
        pthread_mutex_lock(&mix_lock);
        memcpy(b->committed, src->committed, b->size);
        pthread_mutex_unlock(&mix_lock);
        memcpy(GPTR(b->data), b->committed, b->size);
    }''')


def patch_audio(source):
    source = replace(source, "static _Atomic int refillError;\n",
                     "static _Atomic int refillError;\n\n" + AUDIO.read_text(encoding="utf-8"))
    source = replace(source, "    if(!pcm_put(&audio,frames,count)) atomic_fetch_add(&dropped,count);",
                     "    if(!pcm_put(&audio,frames,count)) atomic_fetch_add(&dropped,count);\n"
                     "    else observe_pcm(frames,count);")
    source = replace(source, "        pcm_count(&audio),atomic_load(&refillError));",
                     "        pcm_count(&audio),atomic_load(&refillError));\n    report_pcm();")
    source = replace(source, "        AudioQueueStop(output,true);",
                     "        AudioQueueStop(output,true);\n"
                     "        if(timeline) { AudioQueueDisposeTimeline(output,timeline); timeline=NULL; }")
    return replace(source, "    atomic_store_explicit(&accepting,1,memory_order_release);",
                   "    OSStatus timelineError=AudioQueueCreateTimeline(output,&timeline);\n"
                   "    if(timelineError) ios_trace(\"[DSaudio-clock] create error=%d\",(int)timelineError);\n"
                   "    atomic_fetch_add_explicit(&pcm_epoch,1,memory_order_relaxed);\n"
                   "    atomic_store_explicit(&accepting,1,memory_order_release);")


def patch_gl(source):
    source = replace(source, "void d3d_gl_forget_texture(GLuint tex)\n",
                     "static void flare_written(GLuint texture);\n"
                     "static void flare_texture_forgotten(GLuint texture);\n\n"
                     "void d3d_gl_forget_texture(GLuint tex)\n")
    source = replace(source, "    for (int i = 0; i < 32; ++i) if (unit_tex[i] == tex) unit_tex[i] = 0;",
                     "    flare_texture_forgotten(tex);\n"
                     "    for (int i = 0; i < 32; ++i) if (unit_tex[i] == tex) unit_tex[i] = 0;")
    source = replace(source, "    bind_framebuffer(GL_FRAMEBUFFER, fbo);\n    if (!dev->fbo_dirty) return;",
                     "    bind_framebuffer(GL_FRAMEBUFFER, fbo);\n"
                     "    for (unsigned i = 0; i < 4; ++i) flare_written(fb_color[i].tex);\n"
                     "    if (!dev->fbo_dirty) return;")
    source = replace(source, "        fb_attachment a = attachment_of(usable ? s : NULL);\n",
                     "        fb_attachment a = attachment_of(usable ? s : NULL);\n"
                     "        flare_written(a.tex);\n")
    flare = FLARE.read_text(encoding="utf-8")
    source = replace(source, "static void bind_texture(d3d_device *d, int slot, GLuint unit)\n",
                     flare + "\nstatic void bind_texture(d3d_device *d, int slot, GLuint unit)\n")
    source = replace(source, '''    if (unit_tex[unit] != t->gl || unit_target[unit] != t->target) {
        activate_unit(unit);
        glBindTexture(t->target, t->gl);
        unit_tex[unit] = t->gl;''',
                     '''    GLuint image = slot >= 16 ? flare_vertex_texture(d, t) : t->gl;
    if (unit_tex[unit] != image || unit_target[unit] != t->target) {
        activate_unit(unit);
        glBindTexture(t->target, image);
        unit_tex[unit] = image;''')
    source = replace(source, '''    if (e) void_log("[gl] StretchRect''',
                     '''    if (!e && flare_resolve.source) flare_written(attachment_of(dst).tex);
    if (e) void_log("[gl] StretchRect''')
    return replace(source, "    if (read_fbo) glDeleteFramebuffers(1, &read_fbo);\n",
                   "    drop_flare_copy();\n    if (read_fbo) glDeleteFramebuffers(1, &read_fbo);\n")


def prepare():
    exact = json.loads((RECEIPT / "source-receipt.json").read_text(encoding="utf-8"))
    assert exact["version"] == "0.2.35" and exact["build"] == 17
    assert exact["ipa_sha256"] == "651834473154a6b6d0f8faa7e42df75738317bbd2791533084fece7bf0844bd8"
    changes = {}
    with ZipFile(PARENT) as archive:
        proof = json.loads(archive.read("manifest.json"))
        for name, render in {
            "ios/ios_main.m": lambda s: replace(s, "DS2 I14 launch", "DS2 I15 launch")
                                       .replace("I14 LC   ·   0.2.35", "I15 LC   ·   0.2.36")
                                       .replace("I14     ·     0.2.35", "I15     ·     0.2.36"),
            "ios/DS2Preferences.m": lambda s: replace(s, "0.2.35 · I14", "0.2.36 · I15"),
            "ios/Info.plist": lambda s: replace(replace(s, "<string>0.2.35</string>", "<string>0.2.36</string>"),
                                               "<key>CFBundleVersion</key>\n\t<string>17</string>",
                                               "<key>CFBundleVersion</key>\n\t<string>18</string>"),
            "ios/build_ipa.py": lambda s: replace(replace(s, "arm64-iOS-0.2.35-I14", "arm64-iOS-0.2.36-I15"),
                                                 "SomJs-DS2-iOS-I14", "SomJs-DS2-iOS-I15"),
        }.items():
            before = archive.read(name)
            assert sha(before) == proof[name]["after"], name
            changes[name] = (before, render(before.decode("utf-8")).encode("utf-8"))

    for name, transform in {"ios/host/d3d9_gl.c": patch_gl, "ios/host/dsound.c": patch_dsound,
                            "ios/ios_audio.m": patch_audio}.items():
        receipt = exact["files"][name]
        before = (RECEIPT / receipt["file"]).read_bytes()
        assert len(before) == receipt["source_bytes"] and sha(before) == receipt["source_sha256"], name
        changes[name] = (before, transform(before.decode("utf-8")).encode("utf-8"))
    assert all(a != b for a, b in changes.values())
    info = plistlib.loads(changes["ios/Info.plist"][1])
    assert info["CFBundleIdentifier"] == "com.somjs.ds2.ios.lc"
    assert info["CFBundleVersion"] == "18" and info["CFBundleShortVersionString"] == "0.2.36"
    with ZipFile(OUTPUT, "w") as archive:
        proof = {name: {"before": sha(a), "after": sha(b)} for name, (a, b) in changes.items()}
        archive.writestr(ZipInfo("manifest.json"), json.dumps(proof, indent=2) + "\n", ZIP_DEFLATED)
        for name, (_, data) in changes.items():
            archive.writestr(ZipInfo(name), data, ZIP_DEFLATED)
    print(OUTPUT, sha(OUTPUT.read_bytes()), len(changes))


if __name__ == "__main__":
    prepare()
