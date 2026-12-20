"""Stage the iOS GLES3 zero-color-mask fallback for simulator and device A/B."""
from pathlib import Path
import hashlib
import json
import zipfile

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "work/build/ios-touch"
DEST = BUILD / "i13-mrt-ab"
HOST = "ios/host/d3d9_gl.c"
PRODUCTION = BUILD / "i9/delta" / HOST
SIMULATOR = BUILD / "i11/cpu-base/composite-probe/d3d9_gl.c"

ROUTING = r'''
static const int color_mask_state[4] = { 168, 190, 191, 192 };

/* GLES3 guarantees per-output routing, even without indexed color masks.
 * A zero D3D mask maps to GL_NONE without detaching the texture. The other
 * active outputs share the first enabled output's channel mask on this path.
 * Clear and indexed-mask contexts pass NULL to keep all attachments routed. */
static uint32_t route_color_outputs(const uint32_t *rs, uint32_t frame)
{
    GLenum bufs[4] = { GL_NONE, GL_NONE, GL_NONE, GL_NONE };
    GLsizei count = 1;
    uint32_t shared = 0, disabled = 0;
    static unsigned disabled_reports;
    const unsigned limit = d3d_gl_limits.max_draw_buffers < 4 ? d3d_gl_limits.max_draw_buffers : 4;
    for (unsigned i = 0; i < limit; ++i) {
        if (!fb_color[i].tex || fb_color[i].tex == FB_UNKNOWN) continue;
        count = (GLsizei)i + 1;
        uint32_t m = rs ? rs[color_mask_state[i]] & 15 : 15;
        if (!m) { disabled |= 1u << i; continue; }
        bufs[i] = GL_COLOR_ATTACHMENT0 + (GLenum)i;
        if (!shared) shared = m;
        else if (m != shared && ios_mask_warnings < 8) {
            ++ios_mask_warnings;
            void_log("[ios-render] frame=%u active target %u mask=0x%x differs from shared 0x%x",frame,i,m,shared);
        }
    }
    if (count != fb_buf_count || memcmp(bufs, fb_bufs, sizeof(GLenum) * (size_t)count)) {
        glDrawBuffers(count, bufs);
        memcpy(fb_bufs, bufs, sizeof bufs);
        fb_buf_count = count;
        if (disabled && disabled_reports < 8) {
            ++disabled_reports;
            void_log("[ios-mrt] frame=%u disabled=0x%x shared=0x%x",frame,disabled,shared);
        }
    }
    return shared;
}
'''

MASK_BLOCK = r'''        /* Colour write masks */
        static const int mask_state[4] = { 168, 190, 191, 192 };
        for (int i = 0; i < 4; ++i) {
            uint32_t m = rs[mask_state[i]] & 15;
            if (ios_mask_indexed && i < d3d_gl_limits.max_draw_buffers)
                ios_mask_indexed((GLuint)i,(m & 1)!=0,(m & 2)!=0,(m & 4)!=0,(m & 8)!=0);
            else if (!i)
                glColorMask((m & 1)!=0,(m & 2)!=0,(m & 4)!=0,(m & 8)!=0);
            else if (!ios_mask_indexed && d->rt[i] && m!=(rs[mask_state[0]]&15) && ios_mask_warnings<8) {
                ++ios_mask_warnings;
                void_log("[ios-render] target %d requests mask 0x%x while target 0 uses 0x%x",i,m,rs[mask_state[0]]&15);
            }
        }'''

INDEXED_MASK_BLOCK = r'''        /* Indexed color masks are available on some hosts. */
        if (ios_mask_indexed) for (unsigned i = 0; i < 4 && i < d3d_gl_limits.max_draw_buffers; ++i) {
            uint32_t m = rs[color_mask_state[i]] & 15;
            ios_mask_indexed((GLuint)i,(m & 1)!=0,(m & 2)!=0,(m & 4)!=0,(m & 8)!=0);
        }'''

FALLBACK_DRAW = r'''    if (!ios_mask_indexed) {
        static uint32_t last_shared_mask;
        uint32_t m = route_color_outputs(rs,d->frame);
        if (!valid || last_shared_mask != m) {
            last_shared_mask = m;
            glColorMask((m & 1)!=0,(m & 2)!=0,(m & 4)!=0,(m & 8)!=0);
        }
    }
'''

OLD_ROUTE = r'''        bufs[i] = usable ? GL_COLOR_ATTACHMENT0 + (GLenum)i : GL_NONE;
        if (usable) last = i + 1;
    }
    GLsizei count = last ? last : 1;
    if (count != fb_buf_count || memcmp(bufs, fb_bufs, sizeof(GLenum) * (size_t)count)) {
        glDrawBuffers(count, bufs);
        memcpy(fb_bufs, bufs, sizeof bufs);
        fb_buf_count = count;
    }
'''


def replace(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"Unexpected source anchor: {old!r}")
    return source.replace(old, new, 1)


def patch(source):
    bind = "void d3d_gl_bind_targets(d3d_device *dev)\n"
    source = replace(source, bind, ROUTING + "\n" + bind)
    source = replace(source, "    GLenum bufs[4];\n    int last = 0, changed = 0;", "    int changed = 0;")
    source = replace(source, OLD_ROUTE,
                     "    }\n    if (changed || fb_buf_count < 0) route_color_outputs(NULL,dev->frame);\n")
    source = replace(source, MASK_BLOCK, INDEXED_MASK_BLOCK)
    source = replace(source, "    /* Depth bias, viewport and depth range */\n",
                     FALLBACK_DRAW + "    /* Depth bias, viewport and depth range */\n")
    return replace(source, "        mask |= GL_COLOR_BUFFER_BIT;\n        glColorMask(GL_TRUE, GL_TRUE, GL_TRUE, GL_TRUE);",
                   "        mask |= GL_COLOR_BUFFER_BIT;\n        route_color_outputs(NULL,d->frame);\n"
                   "        glColorMask(GL_TRUE, GL_TRUE, GL_TRUE, GL_TRUE);")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def stage():
    DEST.mkdir(parents=True, exist_ok=True)
    for label, base in (("i12", PRODUCTION), ("sim-composite", SIMULATOR)):
        original = base.read_bytes()
        updated = patch(original.decode("utf-8").replace("\r\n", "\n")).encode("utf-8")
        archive = DEST / ("mrt-zero-mask-" + label + ".zip")
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zip_out:
            zip_out.writestr("manifest.json", json.dumps({HOST: {"before": sha(original), "after": sha(updated)}}, indent=2) + "\n")
            zip_out.writestr(HOST, updated)
        print(label, sha(original), sha(updated), sha(archive.read_bytes()))


if __name__ == "__main__":
    stage()
