"""Produce an isolated iOS guest CPU-count diagnostic A/B from the real I10 sources."""
from pathlib import Path
import hashlib
import json
import zipfile

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "work/build/ios-touch/i11"
BASE = BUILD / "cpu-base"
FILES = ("ios/host/threads.c", "ios/host/power.c")


def sha(content):
    return hashlib.sha256(content).hexdigest()


def change(text, old, new):
    if text.count(old) != 1:
        raise ValueError(old)
    return text.replace(old, new, 1)


def prepare():
    payload, manifest = {}, {}
    for name in FILES:
        original = (BASE / name).read_bytes()
        text = original.decode("utf-8")
        if name.endswith("threads.c"):
            text = change(text, "    if (count > 32) count = 32;",
                          "    if (count > 4) count = 4; /* Diagnostic: expose up to four guest CPUs. */")
            text = change(text, "    guest_process_mask = guest_system_mask;",
                          '    guest_process_mask = guest_system_mask;\n'
                          '    void_log("[ios-cpu-ab] guest_count=%u guest_mask=%08x", guest_cpu_count, guest_system_mask);')
        else:
            text = change(text, "WINAPI_EXPORT(\"powrprof.dll\", CallNtPowerInformation, 5)",
                          "extern uint32_t void_guest_cpu_count(void);\nWINAPI_EXPORT(\"powrprof.dll\", CallNtPowerInformation, 5)")
            text = change(text, "    long cpus = sysconf(_SC_NPROCESSORS_CONF);\n    if (cpus < 1) cpus = 1;\n"
                                "    if (cpus > 32) cpus = 32; /* Same guest processor count as GetSystemInfo. */",
                          "    uint32_t cpus = void_guest_cpu_count();")
        updated = text.encode("utf-8")
        manifest[name] = {"before": sha(original), "after": sha(updated)}
        payload[name] = updated
    out = BUILD / "cpu-ab4.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("manifest.json", json.dumps(manifest, indent=2) + "\n")
        for path, data in payload.items():
            archive.writestr(path, data)
    print(out, sha(out.read_bytes()))


if __name__ == "__main__":
    prepare()
