# R0.9.5 · Lighting

The Android and iOS packages use app version **0.85.5**, with Android version code **83** and iOS build **38**. The patches start from the R0.9.4 build inputs. They contain no game data.

| Patch | Apply from | What changes |
| --- | --- | --- |
| `android-renderer.patch` | Android host directory containing `d3d9_gl.c` | Pixel centers, shadow filter sampling and duplicate glow suppression |
| `ios-renderer.patch` | Build root containing `ios/` | The same changes, light visibility writes and a conditional depth precision fix |
| `ios-release.patch` | The same iOS root | Bundle versions, launcher labels and output filenames |

The Android app keeps its launcher and signing identity. Use version name `0.85.5` and code `83` at resource linking. Preserve the line endings in [the source manifest](source-sha256.json). The Android GL file uses CRLF. [verify.py](verify.py) runs Git on temporary copies and checks the hashes before applying, after applying and after reversing the patches.

```sh
python work/r095/verify.py android /path/to/r094/android/host
python work/r095/verify.py ios /path/to/r094/ios-build-root
```

## Scope

Both hosts align D3D9 pixel coordinates with the source pixel centers. The four-depth read is limited to recognized shadow filters requesting GET4 on DF24. Other sampling modes retain their original behavior. The glow filter compares consecutive draws in the same frame, including the shader pair, target, texture, quad, blend state and constants. It keeps the first draw. It uses no chapter, timing or frame-number checks.

On iOS, a point now lands on the intended light visibility texel. Occlusion still comes from scene depth. On devices that would otherwise use R16F for scene depth, an available RG16F target can also carry the rounding residual. That adds two bytes per pixel for this target, about 1.91 MiB at 1334 × 750. The R32F path and small visibility table retain their previous formats.

## Verification

- On an iPhone SE (3rd generation), the opening was compared with PC footage. Replaying the captured depth samples matched 55 visible and 204 occluded light positions. In the interview, the guard suppressed one repeated glow draw among 445 submissions in the observed window. The diagnostic build included capture hooks. The release excludes those hooks.
- On Adreno 740, an offscreen EGL run linked all 64 captured shader pairs and checked 54,720 shadow samples across three filters and two modes. A separate replay of 442 draws suppressed one duplicate. This test did not play through the Android level.
- The previous black-screen fix, default controls and opt-in Android vibration remain in place. See [the release record](../../docs/versions/R0.9.5.json) and [the packaging checks](../../tools/package_r095.py).

The staged hosts, game input, signing tools and diagnostic captures stay local. These samples cover the observed rendering paths. Other devices, scenes and graphics settings may differ.
