"""Check the entire source history and publish only explicit versions to a pinned GitHub repo."""
import argparse
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess as sp
import sys

OWNER = "SomJsA"
PROJECT = OWNER + "/DeadSpace2-PC2ARM64"
PROJECT_ID = 1499885409
URL = "https://github.com/" + PROJECT + ".git"
ROOT = "c17924ed24091bac5dd8256e238d60d1d5758ef1"
MAIN = "refs/heads/main"
ZERO = "0" * 40
VERSION = r"(?:dev-[0-9]{3,}|R[0-9]+(?:\.[0-9]+)*)"
TAG = re.compile(VERSION)
SUBJECT = re.compile(r"^(" + VERSION + r")(?=$|[\s:：·])")
SAFE_ROOTS = {"android", "config", "docs", "ext", "tools", "work"}
TEXT = set("c h inc cpp java m plist ps1 py sh js in txt md json yml patch html".split())
BLOCKED = set("inputs generated reference analysis keys private credentials output build tmp cache captures evidence logs saves deliverables __pycache__ .git .github".split())
DENY_NAMES = {"pe_tables.inc", "deadspace2.functions.json", "aot_vectors.txt",
              "local.properties", "settings.txt", "env.txt", "ds2.log",
              "render_samples.json", "trace.json", "review.json", "agents.md"}
SECRET = re.compile(
    rb"(?i)(?:github_pat_[a-z0-9_]{22,}|gh[opsru]_[a-z0-9]{25,}|AKIA[A-Z0-9]{16}|"
    rb"sk-[a-z0-9_-]{30,}|xox[baprs]-\w{12,}|-----BEGIN (?:[A-Z0-9 ]*)PRIVATE KEY-----|"
    rb"[a-z]+://[^\s/@]+:[^\s/@]+@|authorization:\s*bearer\s+[A-Za-z0-9._-]{12,}|"
    rb"(?:api[_-]?key|secret[_-]?key|password|access[_-]?token)[\x22\x27]?\s*[:=]\s*[\x22\x27][a-z0-9_+/-]{12,}[\x22\x27]|"
    rb"(?<![a-z0-9])000081[0-9a-f]{2}-[0-9a-f]{16}|[a-z]:[\\/]+users[\\/]+somjs[\\/]+|"
    rb"\b192\.168\.\d{1,3}\.\d{1,3}\b|[a-z0-9+/]{320,})"
)
os.environ.update(GIT_NO_REPLACE_OBJECTS="1", GIT_TERMINAL_PROMPT="0",
                  GH_PROMPT_DISABLED="1", GH_NO_UPDATE_NOTIFIER="1", GH_PAGER="")
GIT = ["git", "-c", "http.followRedirects=false", "-c", "credential.helper=",
       "-c", "credential.https://github.com.helper=",
       "-c", "credential.https://github.com.helper=!gh auth git-credential"]


class Blocked(Exception):
    pass


def require(test, reason):
    if not test:
        raise Blocked(reason)


def call(argv, data=None, timeout=60):
    try:
        p = sp.run(argv, input=data or b"", stdout=sp.PIPE, stderr=sp.PIPE, timeout=timeout)
    except (OSError, sp.TimeoutExpired) as exc:
        raise Blocked("Tool failed or timed out: " + argv[0]) from exc
    # Do not echo a server response, credential prompt or remote URL into a hook log.
    require(p.returncode == 0, "Failed: " + argv[0] + " " + next((v for v in argv[1:] if not v.startswith("-") and "=" not in v), "command") + " (" + str(p.returncode) + ")")
    return p.stdout


def git(*args, data=None, timeout=60):
    return call(GIT + list(args), data, timeout)


def text(*args):
    return git(*args).decode("utf-8").strip()


def require_repository(meta):
    require(meta.get("id") == PROJECT_ID and meta.get("full_name") == PROJECT and
            meta.get("private") is False and meta.get("visibility") == "public" and
            meta.get("archived") is False and meta.get("disabled") is False and
            meta.get("default_branch") == "main" and meta.get("permissions", {}).get("push") is True,
            "Destination identity, visibility or write access check failed")


def repository():
    raw = call(["gh", "api", "--hostname", "github.com", "repos/" + PROJECT], timeout=30)
    require_repository(json.loads(raw))


def check_remote():
    require(text("remote", "get-url", "--push", "--all", "origin") == URL and
            text("remote", "get-url", "--all", "origin") == URL, "Unexpected origin")
    repository()


def path_policy(path):
    p = PurePosixPath(path)
    require(p.as_posix() == path and not p.is_absolute() and not any(c in path for c in "\\:\r\n\t"),
            "Ambiguous Git path")
    if path in (".gitignore", "README.md"):
        return
    if path in {"community-controls/README.md", "community-controls/index.json"} or re.fullmatch(
            r"community-controls/profiles/[a-z0-9][a-z0-9-]{0,62}\.json", path):
        return
    parts = tuple(x.lower() for x in p.parts)
    require(parts[0] in SAFE_ROOTS and not BLOCKED.intersection(parts)
            and not any(i.startswith(".env") or i == ".." for i in parts)
            and parts[-1] not in DENY_NAMES, "Off-limits path: " + path)
    require(p.suffix.lower()[1:] in TEXT or p.name in {"LICENSE", ".gitignore", ".gitattributes"},
            "Unexpected file type: " + path)
    if parts[0] == "work":
        require(len(parts) > 1 and (parts[1] in {"android", "aot", "core", "docs", "host", "ios",
                "tests", "tools", "cmakelists.txt"} or re.fullmatch(r"r\d+(?:-[a-z0-9_-]+)?|wifi-\d+-probe", parts[1])
                or (re.fullmatch(r"tester-\d+", parts[1]) and parts[2:] == ("guide.py",))),
                "Unreviewed work directory: " + path)


def content_policy(data, kind):
    require(b"\0" not in data and not data.startswith((b"MZ\x90", b"\x7fELF", b"PK\x03\x04",
            b"\x89PNG", b"BIGH", b"BINK", b"DDS ", b"\xff\xd8\xff")), "Binary content: " + kind)
    require(not SECRET.search(data), "Potential credential, user data or encoded payload: " + kind)
    require(len(re.findall(rb"(?m)^\s*(?:static\s+)?(?:void|int|unsigned)\s+sub_[0-9a-fA-F]{8}\([^;]*\)\s*\{", data)) < 3,
            "Possible generated game code: " + kind)


def audit(head):
    """Read every unique reachable tree, blob and commit. Check paths even after renames."""
    require(re.fullmatch(r"[0-9a-f]{40}", head), "Expected commit ID")
    require(text("rev-parse", "--is-shallow-repository") == "false", "Need a complete repository")
    require(text("rev-list", "--max-parents=0", head) == ROOT, "History includes an unapproved root")
    ids = git("rev-list", "--objects", "--no-object-names", head)
    sizes = git("cat-file", "--batch-check", data=ids).splitlines()
    total = 0
    for line in sizes:
        oid, kind, size = line.split()
        require(kind in (b"commit", b"tree", b"blob") and int(size) <= 2*1024*1024, "Oversized or unsupported Git object")
        total += int(size)
    require(total < 128*1024*1024, "History size requires a fresh review")
    stream = io.BytesIO(git("cat-file", "--batch", data=ids))
    trees, roots, blobs, paths = {}, [], {}, {}
    for row in sizes:
        require(stream.readline().rstrip(b"\n") == row, "Object stream mismatch")
        oid, kind, size = row.split()
        raw = stream.read(int(size))
        require(stream.read(1) == b"\n", "Truncated Git object")
        key = oid.decode()
        if kind == b"commit":
            content_policy(raw, "commit " + key)
            roots.append(raw.split(b"\n", 1)[0].split()[1].decode())
        elif kind == b"tree":
            trees[key] = raw
        else:
            blobs[key] = raw
    seen = set()

    def walk(prefix, key):
        if (prefix, key) in seen:
            return
        seen.add((prefix, key))
        tree = trees[key]
        off = 0
        while off < len(tree):
            end = tree.index(b"\0", off)
            mode, name = tree[off:end].split(b" ", 1)
            path = prefix + name.decode("utf-8")
            child = tree[end+1:end+21].hex()
            off = end+21
            if mode == b"40000":
                walk(path + "/", child)
            else:
                require(mode in (b"100644", b"100755"), "Symlink or submodule: " + path)
                path_policy(path)
                paths[child] = path

    for root in roots:
        walk("", root)
    require(paths.keys() == blobs.keys(), "Unexpected reachable objects")
    for code, data in blobs.items():
        content_policy(data, paths[code])
    print("Source audit: %d commits, %d blobs, %d bytes" % (len(roots), len(blobs), total))
    return len(roots), len(blobs)


def release_name(title):
    match = SUBJECT.match(title)
    return match.group(1) if match else None


def exact_tag(ref, oid, subjects):
    name = ref.removeprefix("refs/tags/")
    require(ref.startswith("refs/tags/") and TAG.fullmatch(name) and
            name == release_name(subjects.get(oid, "")), "Only matching lightweight version tags on main are allowed")


def validate_update(src, oid, dst, old, head, subjects):
    require(oid != ZERO and src == dst, "Deletion, alternate ref or ref remapping blocked")
    if dst == MAIN:
        require(oid == head and (old == ZERO or old in subjects), "Only a fast-forward of main is allowed")
    else:
        require(old == ZERO, "Existing tags are immutable")
        exact_tag(dst, oid, subjects)


def history():
    head = text("rev-parse", "--verify", MAIN)
    subjects = dict(line.split("\t", 1) for line in git("log", "--format=%H%x09%s", head).decode("utf8").splitlines())
    return head, subjects


def pre_push(remote, url, lines):
    require(remote == "origin" and url == URL, "Only the approved public origin is allowed")
    head, subjects = history()
    for line in lines:
        validate_update(*line.split(), head, subjects)
    audit(head)
    check_remote()


HOOKS = ("pre-push", "post-commit")


def gitdir():
    return Path(text("rev-parse", "--absolute-git-dir"))


def launcher(hook):
    return ('#!/bin/sh\nexec python -I -B "$(git rev-parse --absolute-git-dir)/private-sync/checked.py" '
            + hook + ' "$@"\n').encode("ascii")


def hook_paths():
    d = gitdir()
    require(Path(text("rev-parse", "--git-path", "hooks")).resolve() == (d/"hooks").resolve(),
            "Custom hook path requires a local review")
    return {d/"hooks"/name: launcher(name) for name in HOOKS}


def install():
    check_remote()
    head, _ = history()
    audit(head)
    root = Path(text("rev-parse", "--show-toplevel"))
    src = root/"tools"/"private_sync.py"
    require(src.read_bytes() == git("show", head + ":tools/private_sync.py") and
            Path(__file__).resolve() == src.resolve(), "Install from a reviewed main checkout")
    files = hook_paths()
    files[gitdir()/"private-sync"/"checked.py"] = src.read_bytes()
    for dest, body in files.items():
        require(not dest.is_symlink() and (not dest.exists() or dest.read_bytes() == body),
                "Refusing to overwrite an existing or different hook")
    for dest, body in reversed(list(files.items())):
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists():
            with dest.open("xb") as f:
                f.write(body)
        if dest.name in HOOKS:
            dest.chmod(0o755)
    print("Local guarded pre-push and version post-commit installed")


def remote_refs():
    raw = git("ls-remote", "--refs", "--heads", "--tags", "origin", timeout=60)
    return {ref: oid for oid, ref in (line.split("\t") for line in raw.decode().splitlines())}


def ensure_tag(head, title):
    name = release_name(title)
    if not name:
        return False
    ref = "refs/tags/" + name
    local = text("for-each-ref", "--format=%(objectname)", ref)
    if not local:
        git("update-ref", ref, head, ZERO)
    else:
        require(local == head, "Version tag already points to another commit")
    return True


def sync():
    require(text("symbolic-ref", "-q", "HEAD") == MAIN, "Sync runs only on main")
    head, subjects = history()
    checked = gitdir()/"private-sync"/"checked.py"
    require(checked.is_file() and checked.read_bytes() == Path(__file__).read_bytes() ==
            git("show", head + ":tools/private_sync.py"), "Review and install the committed guard first")
    for dest, body in hook_paths().items():
        require(dest.is_file() and dest.read_bytes() == body and os.access(dest, os.X_OK), "Missing or changed hook")
    audit(head)
    ensure_tag(head, subjects[head])
    desired = {MAIN: head}
    rows = text("for-each-ref", "--format=%(refname) %(objectname)", "refs/tags/").splitlines()
    for row in rows:
        ref, oid = row.split()
        if TAG.fullmatch(ref.removeprefix("refs/tags/")):
            exact_tag(ref, oid, subjects)
            desired[ref] = oid
    check_remote()
    remote = remote_refs()
    specs = []
    for ref, oid in desired.items():
        prev = remote.get(ref, ZERO)
        if prev != oid:
            validate_update(ref, oid, ref, prev, head, subjects)
            specs.append(ref + ":" + ref)
    if specs:
        # The pre-push hook repeats the identity and content checks immediately before upload.
        git("-c", "push.followTags=false", "-c", "push.recurseSubmodules=no",
            "push", "--atomic", "--set-upstream", "origin", *specs, timeout=240)
    repository()
    found = remote_refs()
    require(all(found.get(ref) == oid for ref, oid in desired.items()), "Remote read-back mismatch")
    print("Verified PUBLIC %s main=%s versions=%d updated=%d" % (PROJECT, head, len(desired)-1, len(specs)))


def post_commit():
    if text("rev-parse", "--abbrev-ref", "HEAD") != "main":
        return
    head = text("rev-parse", MAIN)
    if ensure_tag(head, text("log", "-1", "--format=%s", head)):
        sync()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("audit", "install", "sync", *HOOKS))
    parser.add_argument("argv", nargs="*")
    args = parser.parse_args()
    if args.action == "pre-push":
        require(len(args.argv) == 2, "Invalid push hook arguments")
        pre_push(*args.argv, sys.stdin.read().splitlines())
    elif args.action == "post-commit":
        post_commit()
    elif args.action == "audit":
        audit(text("rev-parse", MAIN))
    elif args.action == "install":
        install()
    else:
        sync()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        reason = str(exc) if isinstance(exc, Blocked) else type(exc).__name__
        print("Repository sync stopped. " + reason, file=sys.stderr)
        print("Local commits kept. Check the cause and retry with python -I -B tools/private_sync.py sync", file=sys.stderr)
        raise SystemExit(1)
