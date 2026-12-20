"""Probe cross-program position invariance on the verified SE 3 renderer."""

from pathlib import Path

from prepare_se3_direct import OUT, digest, replace, write_zip


ROOT = Path(__file__).resolve().parents[4]
SOURCE = ROOT / "work/build/r34/i2b/delta/ios/host/d3d9_shader.c"
PIN = "e78a3fd344d5dd2d3670520964464c97915c7d54818331002e02c5ff082d986e"


def shader(source):
    return replace(source, '        w += sprintf(w, "\\nuniform vec2 vpHalfPixel;");',
                   '''        /* Repeated geometry must produce identical clip-space positions in the normal/depth
         * prepass and the material pass. Keep the existing D3D half-pixel correction. */
        w += sprintf(w, "\\ninvariant gl_Position;\\nuniform vec2 vpHalfPixel;");
        static unsigned position_reported;
        if (!__atomic_exchange_n(&position_reported, 1u, __ATOMIC_RELAXED))
            void_log("[ios-vertex] invariant gl_Position enabled");''')


def stage():
    before = SOURCE.read_bytes()
    assert digest(before) == PIN
    after = shader(before.decode()).encode()
    name = "ios/host/d3d9_shader.c"
    write_zip(OUT.with_name("i16-se3-position-invariance.zip"), {name: after},
              {name: {"before": digest(before), "after": digest(after)}})


if __name__ == "__main__":
    stage()
