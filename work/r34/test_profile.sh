#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/../.."
b=work/build/r34
mkdir -p "$b/profile-test/Temp"
cmp work/r34/profile.inc "$b/n1/native/r34_profile.inc"
for f in r34_schema.h r34_profile.inc ds2_smart_display.h; do
    cmp "$b/n1/native/$f" "$b/i2b/delta/ios/host/$f"
done
cc -std=gnu11 -Wall -Wextra -I"$b/n1/native" work/r34/test_profile.c -o "$b/test-profile" -lm
{
    "$b/test-profile" 2376 1080 0 60 2376 1080
    "$b/test-profile" 2376 1080 720 30 1584 720
    "$b/test-profile" 1440 1080 720 45 960 720
    "$b/test-profile" 1334 750 540 60 960 540
    "$b/test-profile" 1334 750 1080 45 1334 750
    "$b/test-profile" 2560 1440 900 30 1600 900
    "$b/test-profile" 2520 1080 1080 60 2400 1080
} > "$b/profile-test/run.txt"
cmp "$b/profile-test/run.txt" evidence/r34/profile-tests.txt
cat "$b/profile-test/run.txt"
