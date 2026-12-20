"""Verify I13 against I12 and assemble its iOS tester distribution."""
import hashlib
import io
import json
from pathlib import Path
import plistlib
import re
import zipfile

from patch_ds2_clflush import verify_fixed

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "work/build/ios-touch/i13/mac-out"
PREVIOUS = ROOT / "deliverables/IOS-I12"
DIST = ROOT / "deliverables/IOS-I13"
IPA = "SomJs-DS2-arm64-iOS-0.2.34-I13-LC.ipa"
SYMBOLS = "SomJs-DS2-iOS-I13-LC-symbols.zip"
GUIDE = "DS2-iOS-I13-English-Guide.html"
KIT = "SomJs-DS2-iOS-I13-Tester.zip"
APP = "Payload/DS2Game.app/"
HELP = {"ds2-help.en.txt", "ds2-help.zh.txt"}


def entry(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def checksums(files):
    return "".join(f"{entry(data)['sha256']}  {name}\n" for name, data in files.items()).encode("ascii")


def guide():
    prior = (PREVIOUS / "DS2-iOS-I12-English-Guide.html").read_text(encoding="utf-8")
    prior = prior.replace("I12", "I13")
    prior = prior.replace("0.2.33", "0.2.34")
    prior = prior.replace(
        "For testers who have already installed the IPA in LiveContainer.",
        "In LiveContainer, import the I13 IPA from Files. If prompted, select the existing DS2 iOS entry for an in-place update.",
    )
    prior = prior.replace(
        "The I6 launcher has Chinese menus. The English game data in <code>ds2DOCUM/game</code> works with that build. In the DS2 iOS I13 launcher,",
        "In the DS2 iOS I13 launcher,",
    )
    prior = prior.replace(
        "Edit gestures, sensitivity or button placement in the matching Compact settings page.",
        "Edit gestures and button placement in the matching Compact settings page. Set look and aim sensitivity under Game Settings.",
    )
    old = "This build leaves the rendering path unchanged."
    assert prior.count(old) == 1
    prior = prior.replace(old, "This build corrects the GLES fallback for zero write masks on color attachments. The Chapter 1 interrogation artifacts still need on-device comparison.")
    section = """
<section>
<h2>I13 touch controls</h2>
<p>In either compact scheme, Standby reload offers Visible, Invisible (still tappable) and Disabled. Visible is the default. In the shop, a quick double-tap on the same item opens the native confirmation after it receives focus.</p>
<p>DV defaults to stationary RIG hold for Locator. Hold still and release to start navigation. Drag inward to switch weapons even if you have already reached the hold threshold. SomJs leaves stationary RIG hold for Locator off by default.</p>
<p>In flight, the Interact cross maps up to Melee, left to Reload, right to Stasis and down to Stomp. Hold and release its center for take-off or landing. Turn off either bottom button in Preferences, or restore Recenter and Land to the vertical swipes. A tap on Interact sends the interaction without a separate blue text panel.</p>
</section>
"""
    assert prior.count("</main>") == 1
    return prior.replace("</main>", section + "</main>").encode("utf-8")


def run():
    verify = (BUILD / "verify.txt").read_text(encoding="utf-8")
    payload = {}
    for name in (IPA, SYMBOLS):
        data = (BUILD / name).read_bytes()
        match = re.search(r"(?m)^" + re.escape(name) + r" (\d+) ([\da-f]{64})$", verify)
        assert match and entry(data) == {"bytes": int(match[1]), "sha256": match[2]}, name
        payload[name] = data

    with zipfile.ZipFile(BUILD / IPA) as current, zipfile.ZipFile(PREVIOUS / IPA.replace("0.2.34-I13", "0.2.33-I12")) as prior:
        assert current.testzip() is None and set(current.namelist()) == set(prior.namelist())
        info = plistlib.loads(current.read(APP + "Info.plist"))
        expected = plistlib.loads(prior.read(APP + "Info.plist"))
        expected.update(CFBundleShortVersionString="0.2.34", CFBundleVersion="16")
        assert info == expected and info["CFBundleIdentifier"] == "com.somjs.ds2.ios.lc"
        executable = current.read(APP + "DS2Game")
        verify_fixed(executable)
        assert b"[ios-mrt] frame=%u disabled=0x%x shared=0x%x" in executable
        changed = {name for name in current.namelist()
                   if not name.startswith(APP + "_CodeSignature/") and current.read(name) != prior.read(name)}
        assert changed == {APP + name for name in {"Info.plist", "DS2Game", *HELP}}, changed
        with zipfile.ZipFile(BUILD.parent / "i13-controls-mrt.zip") as delta:
            for name in HELP:
                assert current.read(APP + name) == delta.read("ios/" + name)

    with zipfile.ZipFile(BUILD / SYMBOLS) as current, zipfile.ZipFile(PREVIOUS / SYMBOLS.replace("I13", "I12")) as prior:
        assert current.testzip() is None
        assert current.read("objects.txt") == prior.read("objects.txt")
        assert len(set(current.read("objects.txt").decode().splitlines())) == 806

    uuid = re.findall(r"(?im)^UUID:\s+([a-f0-9-]{36})", verify)
    assert len(uuid) >= 2 and len(set(uuid)) == 1, uuid
    payload[GUIDE] = guide()
    DIST.mkdir(parents=True, exist_ok=True)
    for name, data in payload.items():
        (DIST / name).write_bytes(data)

    kit_contents = {name: payload[name] for name in (IPA, GUIDE)}
    kit_contents["Read Me.txt"] = ("DS2 iOS I13 0.2.34 (16)\n"
                                   f"Open {GUIDE} for installation and touch controls.\n"
                                   "Select the existing DS2 iOS app if prompted by LiveContainer. Use without JIT.\n").encode()
    kit_contents["SHA256SUMS.txt"] = checksums(kit_contents)
    kit = io.BytesIO()
    with zipfile.ZipFile(kit, "w") as archive:
        for name, data in kit_contents.items():
            archive.writestr(zipfile.ZipInfo(name), data, zipfile.ZIP_STORED if name == IPA else zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(kit) as archive:
        assert archive.testzip() is None and set(archive.namelist()) == set(kit_contents)
        assert all(archive.read(name) == data for name, data in kit_contents.items())
    payload[KIT] = kit.getvalue()
    (DIST / KIT).write_bytes(payload[KIT])
    (DIST / "SHA256SUMS.txt").write_bytes(checksums(payload))
    record = {
        "version": "0.2.34", "build": 16, "tag": "dev-066",
        "bundleId": info["CFBundleIdentifier"], "displayName": info["CFBundleDisplayName"],
        "uuid": uuid[0], "aotObjects": 806, "hostObjects": 70,
        "touchValidation": "iPhoneOS compile; simulator skipped at user request",
        "renderValidation": "exact C routing and telemetry checks; zero-mask semantics exercised before I13 in EAGL3 fixture",
        "physicalGameplayTested": False,
        "files": {name: entry(data) for name, data in payload.items()},
    }
    (ROOT / "docs/versions/dev-066.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(record))


if __name__ == "__main__":
    run()
