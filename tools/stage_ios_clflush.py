"""Stage I10 on an isolated copy of the verified I9 iOS build root."""

import argparse
import hashlib
import json
from pathlib import Path

from patch_ds2_clflush import patch_generated, replace_once


AOT = "generated/deadspace2/functions_0354.c"
JOURNAL = "ios/DS2Diagnostics.m"
JOURNAL_ANCHOR = '        if (!text.length) continue;'
COUNTERS = '''
        if ([name isEqualToString:@"ds2.log"]) {
            NSUInteger first=[text componentsSeparatedByString:@"[clflush] no-op site=00853E70"].count-1;
            NSUInteger second=[text componentsSeparatedByString:@"[clflush] no-op site=00853E77"].count-1;
            [report appendFormat:@"\\nCLFLUSH 00853E70 markers=%lu; 00853E77 markers=%lu\\n"
                @"Each site logs up to four hits. Zero means the exported text contains no marker.\\n",
                (unsigned long)first,(unsigned long)second];
        }'''


def version_main(text):
    old = '    _tag=label([NSBundle.mainBundle.infoDictionary[@"DS2LCSharedData"] boolValue]?@"iOS   /   I9 LC   ·   0.2.30":@"iOS    /    I9     ·     0.2.30",12,UIFontWeightMedium,cyan());'
    text = replace_once(text, old, old.replace("I9", "I10").replace("0.2.30", "0.2.31"))
    return replace_once(text, "DS2 I9 launch", "DS2 I10 launch")


def version_package(text):
    text = replace_once(text, "SomJs-DS2-arm64-iOS-0.2.30-I9", "SomJs-DS2-arm64-iOS-0.2.31-I10")
    return replace_once(text, "SomJs-DS2-iOS-I9", "SomJs-DS2-iOS-I10")


def version_info(text):
    text = replace_once(text, "<string>0.2.30</string>", "<string>0.2.31</string>")
    return replace_once(text, "<key>CFBundleVersion</key>\n\t<string>12</string>",
                        "<key>CFBundleVersion</key>\n\t<string>13</string>")


EDITS = {
    AOT: patch_generated,
    "ios/Info.plist": version_info,
    "ios/ios_main.m": version_main,
    "ios/build_ipa.py": version_package,
    "ios/DS2Preferences.m": lambda text: replace_once(text, "DS2 iOS   /   0.2.30 · I9", "DS2 iOS   /   0.2.31 · I10"),
    JOURNAL: lambda text: replace_once(text, JOURNAL_ANCHOR, JOURNAL_ANCHOR + COUNTERS),
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def stage(root, expected, dry_run):
    if set(expected) != set(EDITS):
        raise ValueError("Unexpected I10 input manifest")
    payload = {}
    proof = {}
    for name, edit in EDITS.items():
        original = (root / name).read_bytes()
        if digest(original) != expected[name]:
            raise ValueError(f"I9 source mismatch at {name}: {digest(original)}")
        text = original.decode("utf-8").replace("\r\n", "\n")
        patched = edit(text).encode("utf-8")
        payload[name] = patched
        proof[name] = {"before": expected[name], "after": digest(patched), "bytes": len(patched)}
    if not dry_run:
        for name, data in payload.items():
            (root / name).write_bytes(data)
    return proof


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve()
    if not args.dry_run and root != Path("/Volumes/MACusb/ds2-ios-i10/base").resolve():
        raise SystemExit(f"Expected the independent I10 build root, got {root}")
    print(json.dumps(stage(root, json.loads(args.manifest.read_text(encoding="utf-8")), args.dry_run), indent=2))
