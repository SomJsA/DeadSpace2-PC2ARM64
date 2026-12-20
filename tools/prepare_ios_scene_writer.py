"""Stage a bounded simulator trace of the write before the final scene composite."""
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "work/build/ios-touch/i11"
PARENT = BUILD / "cpu-base/composite-probe/d3d9_gl.c"
NAME = "ios/host/d3d9_gl.c"

PROBE = r'''
/* Read-only I11 simulator trace: first matching scene-colour write per
 * captured frame. Limit observations to three writes per run. */
static unsigned scene_writer_captures;
static uint32_t scene_writer_frame;
static unsigned scene_writer_have_shader;

static void scene_writer_bytecode(const d3d_shader *shader, const char *name)
{
    char path[1100];
    snprintf(path,sizeof path,"%s/frames/%s",void_data_dir(),name);
    FILE *out=fopen(path,"wb");
    if (!out) return;
    fwrite(shader->bytecode,1,shader->size,out);
    fclose(out);
}

static int scene_writer_before(d3d_device *d, d3d_shader *vs, d3d_shader *ps,
    uint32_t sampler_mask, uint32_t primitive, uint32_t count, unsigned indexed)
{
    if (!sim_pass_frames || scene_writer_captures>=3 ||
        (scene_writer_captures && scene_writer_frame==d->frame) || !d->rt[0] ||
        shader_tag(vs)!=0xB457DD91u || shader_tag(ps)!=0xF06E5B68u) return 0;
    ++scene_writer_captures;
    scene_writer_frame=d->frame;
    const GLuint target=fb_color[0].tex;
    GLboolean mask[4];
    GLint viewport[4], scissor[4];
    glGetBooleanv(GL_COLOR_WRITEMASK,mask);
    glGetIntegerv(GL_VIEWPORT,viewport);
    glGetIntegerv(GL_SCISSOR_BOX,scissor);
    void_log("[sim-writer] frame=%u draw=%llu target=%u mode=%u count=%u indexed=%d "
        "depth=%u stencil=%u blend=%u cull=%u scissor=%u write=%u%u%u%u "
        "viewport=%d,%d,%d,%d box=%d,%d,%d,%d samplers=%04X",
        d->frame,(unsigned long long)draw_calls,target,primitive,count,indexed,
        glIsEnabled(GL_DEPTH_TEST),glIsEnabled(GL_STENCIL_TEST),glIsEnabled(GL_BLEND),
        glIsEnabled(GL_CULL_FACE),glIsEnabled(GL_SCISSOR_TEST),mask[0],mask[1],mask[2],mask[3],
        viewport[0],viewport[1],viewport[2],viewport[3],scissor[0],scissor[1],scissor[2],scissor[3],sampler_mask);
    if (!scene_writer_have_shader) {
        scene_writer_have_shader=1;
        scene_writer_bytecode(vs,"scene-writer-vs.bin");
        scene_writer_bytecode(ps,"scene-writer-ps.bin");
    }
    trace_dump(d,d->rt[0],"sim-writer target before");
    unsigned dumps=0;
    for (unsigned slot=0;slot<16;++slot) {
        if (!(sampler_mask&(1u<<slot))) continue;
        d3d_texture *t=(d3d_texture *)d->st.textures[slot];
        if (!t || t->rtype!=D3DRTYPE_TEXTURE || !t->surfaces || !t->surfaces[0]) {
            void_log("[sim-writer] frame=%u slot=%u non-2D/empty",d->frame,slot);continue;
        }
        GLuint tex=attachment_of(t->surfaces[0]).tex;
        void_log("[sim-writer] frame=%u slot=%u tex=%u %ux%u format=%u alias=%d",
            d->frame,slot,tex,t->width,t->height,t->surfaces[0]->format,tex==target);
        sim_pass_history(d->frame,tex);
        if (tex!=target && tex!=FB_UNKNOWN && t->width>=128 && t->height>=96 && dumps<4) {
            char label[64];snprintf(label,sizeof label,"sim-writer input %u",slot);
            trace_dump(d,t->surfaces[0],label);
            ++dumps;
        }
    }
    return 1;
}

'''


def replace(source, anchor, value):
    if source.count(anchor) != 1:
        raise ValueError(anchor)
    return source.replace(anchor, value)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def prepare():
    original = PARENT.read_bytes()
    parent_proof = json.loads((PARENT.parent / "probe-delta.json").read_text(encoding="utf-8"))
    assert sha(original) == parent_proof[NAME][1], "Expected the verified nearest/composite probe source"
    source = original.decode("utf-8")
    anchor = "static int gl_draw(d3d_device *d, uint32_t primitive, uint32_t start_vertex, uint32_t vertex_count,"
    source = replace(source, anchor, PROBE + anchor)
    anchor = "    gpu_profile_begin(d->frame);\n    GLenum mode = gl_mode(primitive);"
    source = replace(source, anchor, "    int writer_capture=scene_writer_before(d,vs,ps,ps_samplers,primitive,vertex_count,indexed);\n" + anchor)
    anchor = "    if (sim_pass_frames) sim_pass_draw(d,vs,ps,ps_samplers);"
    source = replace(source, anchor, '    if (writer_capture) trace_dump(d,d->rt[0],"sim-writer target after");\n' + anchor)
    updated = source.encode("utf-8")
    out = BUILD / "scene-writer-probe.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("manifest.json", json.dumps({NAME: {"before": sha(original), "after": sha(updated)}}, indent=2) + "\n")
        archive.writestr(NAME, updated)
    print(out, sha(out.read_bytes()))


if __name__ == "__main__":
    prepare()
