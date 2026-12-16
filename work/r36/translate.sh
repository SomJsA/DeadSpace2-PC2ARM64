# Rebuild the six offline GLSL sources using the engine's own translator.
set -eu
cd "$(dirname "$0")/../.."
out="$PWD/work/build/r36/mojo"
mkdir -p "$out"
here="$PWD/work/r36"
cd ext/android-win32-d3d9-host/reference/mojoshader
cc -std=gnu11 -O1 -I. -Iprofiles -DMOJOSHADER_NO_VERSION_INCLUDE -DSUPPORT_PROFILE_SPIRV=0 -DSUPPORT_PROFILE_GLSPIRV=0 -DSUPPORT_PROFILE_METAL=0 -DSUPPORT_PROFILE_ARB1=0 -DSUPPORT_PROFILE_ARB1_NV=0 -DSUPPORT_PROFILE_HLSL=0 -DSUPPORT_PROFILE_BYTECODE=0 -DSUPPORT_PROFILE_D3D=0 "$here/translate.c" mojoshader.c mojoshader_common.c profiles/mojoshader_profile_common.c profiles/mojoshader_profile_glsl.c -o "$out/translate" -lm
cd "$out"
for sh in *.bin; do ./translate < "$sh" > "$sh.glsl"; done
wc -c *.glsl
