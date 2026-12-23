"""Build the synchronized R0.9.2 Android release with the QTE input-gap fix."""

import build_qte_hold_variants as variants
import build_qte_input_gap as gap
import shutil


VERSION = "0.85.2"
RELEASE = "R0.9.2"
CODE = 73


def patch_release(src, variant, base_patch):
    gap.ORIGINAL_PATCH = base_patch
    gap.patch_gap(src, variant)
    variants.replace(src / "MainActivity.java",
                     'title.setText("DeadSpace2Port   ·   R0.9.1 · QTE input-gap test");',
                     f'title.setText("DeadSpace2Port   ·   {RELEASE}");')
    variants.replace(src / "LauncherSettings.java",
                     'title("DeadSpace2Port   ·   R0.9.1");',
                     f'title("DeadSpace2Port   ·   {RELEASE}");')


def main():
    output = variants.R / "work/build/r092/android"
    output.mkdir(parents=True, exist_ok=True)
    release_dir = output / "release"
    if release_dir.exists():
        shutil.rmtree(release_dir)
    original = variants.patch_java
    variants.patch_java = lambda src, variant: patch_release(src, variant, original)
    try:
        variants.build_variant("release", "mode-aware", VERSION, CODE, output)
    finally:
        variants.patch_java = original


if __name__ == "__main__":
    main()
