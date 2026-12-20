"""Verify that a mobile release contains both platform installers and guides."""

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "deliverables/R0.85"
INDEX = ROOT / "docs/versions/R0.85.json"
REQUIRED = {
    "SomJs-DS2-Android-arm64-0.85.apk",
    "SomJs-DS2-arm64-iOS-0.85-R0.85-LC.ipa",
    "SomJs-DS2-Android-R0.85-Tester.zip",
    "SomJs-DS2-iOS-R0.85-Tester.zip",
    "DS2-R0.85-Guide.en.html",
    "DS2-R0.85-Guide.zh-Hans.html",
}


def digest(path):
    data = path.read_bytes()
    return len(data), hashlib.sha256(data).hexdigest()


def main():
    record = json.loads(INDEX.read_text(encoding="utf-8"))
    assert record["tag"] == "R0.85"
    assert record["title"] == "R0.85"
    assert record["version"] == "0.85"
    assert record["channel"] == "stable"
    assert record["android"]["packageId"] == "com.somjs.ds2.android"
    assert record["ios"]["bundleId"] == "com.somjs.ds2.ios.lc"
    assert set(record["files"]) == REQUIRED
    for name in REQUIRED:
        path = DIST / name
        assert path.is_file(), name
        size, sha = digest(path)
        assert record["files"][name]["bytes"] == size, name
        assert record["files"][name]["sha256"] == sha, name
    sums = (DIST / "SHA256SUMS.txt").read_text(encoding="ascii")
    assert {line.split(maxsplit=1)[1] for line in sums.splitlines() if line.strip()} == REQUIRED
    print("Verified synchronized Android and iOS R0.85 formal release bundle")


if __name__ == "__main__":
    main()
