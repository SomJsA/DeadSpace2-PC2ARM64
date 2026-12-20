/* This image's three flare readers use the vfx_visibility handle at 0x02033350.
 * Light visibility is rendered into the original texture. Vertex sampling
 * uses a separate GL image so pending render-target storage is resolved. */
static struct {
    GLuint source, image, read_fbo, draw_fbo, failed;
    uint32_t width, height, format, frame;
    int dirty;
} flare_resolve;
static unsigned flare_reports;

static int is_flare_visibility(const d3d_texture *t)
{
    const uint32_t handle = MEM32(0x02033350);
    if (!t->com.guest || !handle || handle >= 0x1000) return 0;
    const uint32_t entry = 0x020E04D8 + handle * 60;
    return MEM32(entry + 24) == t->com.guest;
}

static void drop_flare_copy(void)
{
    if (flare_resolve.image) {
        d3d_gl_forget_texture(flare_resolve.image);
        glDeleteTextures(1, &flare_resolve.image);
    }
    if (flare_resolve.read_fbo) glDeleteFramebuffers(1, &flare_resolve.read_fbo);
    if (flare_resolve.draw_fbo) glDeleteFramebuffers(1, &flare_resolve.draw_fbo);
    memset(&flare_resolve, 0, sizeof flare_resolve);
}

static void flare_written(GLuint texture)
{
    if (texture && texture == flare_resolve.source) flare_resolve.dirty = 1;
}

static void flare_texture_forgotten(GLuint texture)
{
    if (texture == flare_resolve.source) flare_resolve.source = 0;
    if (texture == flare_resolve.failed) flare_resolve.failed = 0;
}

static void allocate_flare_copy(const d3d_texture *t)
{
    drop_flare_copy();
    const int last_unit = active_unit;
    activate_unit(upload_unit);
    GLint old_binding = 0;
    glGetIntegerv(GL_TEXTURE_BINDING_2D, &old_binding);
    glBindTexture(GL_TEXTURE_2D, t->gl);
    const GLenum channel[] = { GL_TEXTURE_SWIZZLE_R, GL_TEXTURE_SWIZZLE_G,
                               GL_TEXTURE_SWIZZLE_B, GL_TEXTURE_SWIZZLE_A };
    GLint swizzle[4];
    for (unsigned i = 0; i < 4; ++i)
        glGetTexParameteriv(GL_TEXTURE_2D, channel[i], &swizzle[i]);
    glGenTextures(1, &flare_resolve.image);
    glBindTexture(GL_TEXTURE_2D, flare_resolve.image);
    glTexStorage2D(GL_TEXTURE_2D, 1, ios_target_format(t->fmt->internal),
                   (GLsizei)t->width, (GLsizei)t->height);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAX_LEVEL, 0);
    for (unsigned i = 0; i < 4; ++i)
        glTexParameteri(GL_TEXTURE_2D, channel[i], swizzle[i]);
    glBindTexture(GL_TEXTURE_2D, (GLuint)old_binding);
    if (last_unit >= 0) activate_unit((GLuint)last_unit);
    glGenFramebuffers(1, &flare_resolve.read_fbo);
    glGenFramebuffers(1, &flare_resolve.draw_fbo);
    flare_resolve.width = t->width;
    flare_resolve.height = t->height;
    flare_resolve.format = t->format;
}

static int copy_flare_level_zero(const d3d_texture *t)
{
    const GLuint old_read = bound_read_fb, old_draw = bound_draw_fb;
    if (old_read == FB_UNKNOWN || old_draw == FB_UNKNOWN) return 0;
    bind_framebuffer(GL_READ_FRAMEBUFFER, flare_resolve.read_fbo);
    glFramebufferTexture2D(GL_READ_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, t->gl, 0);
    glReadBuffer(GL_COLOR_ATTACHMENT0);
    bind_framebuffer(GL_DRAW_FRAMEBUFFER, flare_resolve.draw_fbo);
    glFramebufferTexture2D(GL_DRAW_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, flare_resolve.image, 0);
    const GLenum color = GL_COLOR_ATTACHMENT0;
    glDrawBuffers(1, &color);
    int complete = glCheckFramebufferStatus(GL_READ_FRAMEBUFFER) == GL_FRAMEBUFFER_COMPLETE &&
                   glCheckFramebufferStatus(GL_DRAW_FRAMEBUFFER) == GL_FRAMEBUFFER_COMPLETE;
    if (complete) {
        GLboolean scissor = glIsEnabled(GL_SCISSOR_TEST), mask[4];
        glGetBooleanv(GL_COLOR_WRITEMASK, mask);
        glDisable(GL_SCISSOR_TEST);
        glColorMask(GL_TRUE, GL_TRUE, GL_TRUE, GL_TRUE);
        glBlitFramebuffer(0, 0, (GLint)t->width, (GLint)t->height,
                          0, 0, (GLint)t->width, (GLint)t->height,
                          GL_COLOR_BUFFER_BIT, GL_NEAREST);
        glColorMask(mask[0], mask[1], mask[2], mask[3]);
        if (scissor) glEnable(GL_SCISSOR_TEST);
    }
    GLenum error = glGetError();
    bind_framebuffer(GL_READ_FRAMEBUFFER, old_read);
    bind_framebuffer(GL_DRAW_FRAMEBUFFER, old_draw);
    return complete && !error;
}

static GLuint flare_vertex_texture(d3d_device *d, d3d_texture *t)
{
    if (!is_flare_visibility(t) || flare_resolve.failed == t->gl) return t->gl;
    if (ios_mask_indexed || t->target != GL_TEXTURE_2D || t->levels != 1 ||
        !(t->usage & D3DUSAGE_RENDERTARGET) || !t->fmt || !t->fmt->internal ||
        t->fmt->depth || !t->width || !t->height || t->width > 2048 || t->height > 2048) {
        flare_resolve.failed = t->gl;
        void_log("[ios-flare] unsupported frame=%u source=%u size=%ux%u fmt=%u levels=%u usage=%x",
                 d->frame, t->gl, t->width, t->height, t->format, t->levels, t->usage);
        return t->gl;
    }
    if (!flare_resolve.image || flare_resolve.width != t->width ||
        flare_resolve.height != t->height || flare_resolve.format != t->format)
        allocate_flare_copy(t);

    if (flare_resolve.source != t->gl || flare_resolve.dirty || flare_resolve.frame != d->frame) {
        if (!copy_flare_level_zero(t)) {
            flare_resolve.failed = t->gl;
            void_log("[ios-flare] copy failed frame=%u source=%u", d->frame, t->gl);
            return t->gl;
        }
        flare_resolve.source = t->gl;
        flare_resolve.frame = d->frame;
        flare_resolve.dirty = 0;
        if (flare_reports++ < 8)
            void_log("[ios-flare] resolved frame=%u source=%u copy=%u size=%ux%u fmt=%u",
                     d->frame, t->gl, flare_resolve.image, t->width, t->height, t->format);
    }
    return flare_resolve.image;
}
