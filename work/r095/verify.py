"""Rehearse a forward and reverse application on scratch copies of R0.9.4 inputs."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent


def checked(path, expected):
    data = path.read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError(f"Unexpected bytes in {path.name}")
    return data


def verify(platform, source):
    manifest = json.loads((ROOT / "source-sha256.json").read_bytes())
    names = [p for p in manifest["patches"] if p.startswith(platform + "-")]
    if not names:
        raise ValueError(platform)
    with TemporaryDirectory(prefix="ds2-render-") as tmp:
        scratch = Path(tmp)
        for name in names:
            spec = manifest["patches"][name]
            patch = ROOT / name
            checked(patch, spec["sha256"])
            for rel, values in spec["files"].items():
                target = (scratch / rel).resolve()
                if not target.is_relative_to(scratch.resolve()) or target.exists():
                    raise ValueError(rel)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(checked(source / rel, values["before"]))
            for flags, which in [([], "after"), (["--reverse"], "before")]:
                cmd = ["git", "-c", "core.autocrlf=false", "apply", "--no-index",
                       "--whitespace=nowarn", *flags, str(patch)]
                subprocess.run(cmd, cwd=scratch, check=True)
                for rel, values in spec["files"].items():
                    checked(scratch / rel, values[which])
            print(f"Verified {name} in both directions")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("platform", choices=("android", "ios"))
    parser.add_argument("source", type=Path, help="R0.9.4 Android host folder or iOS build root")
    args = parser.parse_args()
    verify(args.platform, args.source.resolve())
