"""Run Android rumble routing tests without installing a package."""
from pathlib import Path
import argparse
import subprocess
import tempfile

from android_fakes import fake_sources


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Staged Android Java source directory")
    source = parser.parse_args().source
    tests = Path(__file__).resolve().parent
    controller = tests.parents[1] / "android/controls/tests/HardwareTest.java"
    with tempfile.TemporaryDirectory() as scratch:
        out = Path(scratch)
        subprocess.run(["javac", "-encoding", "UTF-8", "--release", "8", "-d", out,
                        source / "RumbleEngine.java", source / "AndroidRumble.java",
                        source / "GamepadState.java", tests / "RumbleTest.java",
                        tests / "AndroidRouteTest.java", controller, *fake_sources(out)], check=True)
        for case in ("RumbleTest", "HardwareTest", "AndroidRouteTest"):
            subprocess.run(["java", "-cp", out, "io.github.ds2port." + case], check=True)


if __name__ == "__main__":
    main()
