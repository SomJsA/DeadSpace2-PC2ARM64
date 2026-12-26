# R0.9.4 source changes

The two installers ship as DeadSpace2Port 0.85.4. The baseline is the [dev-073 source commit](https://github.com/SomJsA/DeadSpace2-PC2ARM64/commit/4261d8293959107fd79fcf124a2ef2d5b03bdda2). Its [upper-left controls](../r093-lb-top-left/README.md) are part of this release. The old prerelease is no longer required for installation.

## Applying the changes

Apply each patch with `git apply` from the corresponding **staging root** after the dev-073 changes. The source manifest lists the exact before and after SHA-256 values. Each patch was applied to a fresh copy of its inputs and the resulting files were compared with the build sources.

| Patch | Staging input | Effect |
| --- | --- | --- |
| `android-launcher.patch` | `src/*.java`, `AndroidManifest.xml` and `assets/ds2-settings.json` | Launcher, diagnostics, vibration settings and lifecycle handling. Pass version name 0.85.4 and code 79 at Android resource linking. |
| `android-shader.patch` | `host/d3d9_shader.c` with LF line endings | Emit `invariant gl_Position;` at global scope before use, retaining the existing multipass position requirement. |
| `ios-release.patch` | `ios/` under the iOS staging root | LC build 34, labels, metadata and package names. Controls and renderer match build 33. |

The native bridge already exposes the XInput rumble values on Android. Output is opt-in. The current controller is preferred in Auto mode, with a device fallback when no usable controller motor is available. Controller only does not fall back. Loss of focus, pause, ownership changes and disconnect cancel outstanding vibration. Touch feedback is independent.

## Checks

Run `python work/r094/tests/run_rumble.py <staged-android-src>` with a JDK on PATH. Tests use fake Android APIs and do not probe physical motors. The ten distinct vertex shaders from the black-screen report compiled after the fix on both tested ANGLE backends. Verification on Exynos 2400e and Helio G99 phones remains open.

The [packaging tool](../../tools/package_r094.py) verifies the installers, paired symbols, both Android and iOS settings, the update index and the tester archives against signed build receipts. Game files, local diagnostic logs, signing material and generated build inputs are excluded from source control.

[Release notes](../../docs/versions/r0.9.4-release-notes.md) · [Versions and checksums](../../docs/versions/R0.9.4.json)

## Latter_Brilliant control guides

The [bilingual control reference](../../docs/controls/README.md) includes two SVG source diagrams. The standalone HTML lets readers preview each state of the upper-left control and switch languages offline. Run `python tools/latter_brilliant_guide.py <workspace>/work/build/r094/lb` with Playwright and Chromium to export the page and both 1120 × 1824 PNGs. The exact PNG hashes depend on the browser build and installed fonts. The tester ZIPs retain the build-time guides. The three additional files share the release checksum list.
