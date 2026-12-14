/* Weak stand-in for vkd3d-shader's HLSL compiler.
 *
 * The GLES/MojoShader build does not link android-port-native-libs, so D3DXCompileShader
 * fails cleanly instead of failing the link. Built with vkd3d-shader, hlsl_vkd3d.c's
 * strong definition wins. Signature: android-win32-d3d9-host/host/host64.h. */
#include <stddef.h>
#include <stdint.h>

__attribute__((weak)) int void_hlsl_compile(
    const char *source, size_t size, const char *entry, const char *profile,
    uint32_t flags, const char *const *macro_names, const char *const *macro_values,
    unsigned macro_count, const char *const *include_names,
    const unsigned char *const *include_data, const uint32_t *include_sizes,
    unsigned include_count, void **code, size_t *code_size, char **messages)
{
    (void)source; (void)size; (void)entry; (void)profile; (void)flags;
    (void)macro_names; (void)macro_values; (void)macro_count;
    (void)include_names; (void)include_data; (void)include_sizes; (void)include_count;
    *code = NULL;
    *code_size = 0;
    *messages = NULL;
    return 0;
}
