"""Offline policy checks. These tests use no credentials, network or writable Git repository."""
from pathlib import Path
import importlib.util
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("private_sync", Path(__file__).with_name("private_sync.py"))
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)


class TestPrivateSync(unittest.TestCase):
    def test_repository_pin(self):
        ok = dict(id=g.PROJECT_ID, full_name=g.PROJECT, private=False,
                  visibility="public", permissions={"push": True},
                  archived=False, disabled=False, default_branch="main")
        g.require_repository(ok)
        for key, value in (("id", 1), ("private", True), ("visibility", "private"),
                           ("full_name", "Unknown/New"), ("archived", True), ("permissions", {})):
            self.assertRaises(g.Blocked, g.require_repository, {**ok, key: value})

    def test_forbidden_material(self):
        for path in ("evidence/status.md", "reference/x.c", "tools/output/tmp.txt",
                     "work/keys/password.txt", "android/game/pe_tables.inc", "work/build/tmp.py",
                     "work/r45/test.apk", "work/android/release.jks", "work/r45/game.dat",
                     "work/r45/file.deadspace2saved", "work/r45/.env", "docs/demo.png",
                     "work/tester-0222/archive.zip", "tools/../inputs/secret.txt"):
            self.assertRaises(g.Blocked, g.path_policy, path)
        for blob in (b"ghp_" + b"x"*36, b"\0", b"-----BEGIN " + b"PRIVATE KEY-----",
                     b"password" + b"='abcdefghijklmnop'", b"MZ\x90"):
            self.assertRaises(g.Blocked, g.content_policy, blob, "test")
        g.path_policy("work/r45/demo.java")
        g.content_policy(b"int main() { return 0; }", "test")

    def test_ref_policy(self):
        old, head = "a"*40, "b"*40
        titles = {old:"initial", head:"dev-045 · test"}
        r = "refs/tags/dev-045"
        g.validate_update(g.MAIN, head, g.MAIN, old, head, titles)
        g.validate_update(r, head, r, g.ZERO, head, titles)
        for args in [(g.MAIN, head, g.MAIN, "e"*40), (g.MAIN, g.ZERO, g.MAIN, head),
                     (g.MAIN, head, "refs/heads/archive", g.ZERO), (r, head, r, old),
                     (r, old, r, g.ZERO), ("refs/heads/old", old, "refs/heads/old", g.ZERO)]:
            self.assertRaises(g.Blocked, g.validate_update, *args, head, titles)
        self.assertRaises(g.Blocked, g.pre_push, "mirror", g.URL, [])
        self.assertRaises(g.Blocked, g.pre_push, "origin", "https://example.invalid", [])

    def test_version_trigger(self):
        self.assertEqual(g.release_name("dev-045 · example"), "dev-045")
        self.assertEqual(g.release_name("R1.0 · approved release"), "R1.0")
        for title in ("work in progress", "docs for dev-045", "revert dev-045", "dev-045draft"):
            self.assertIsNone(g.release_name(title))
        with patch.object(g, "text", side_effect=["main", "a"*40, "dev-045 · test", ""]), \
             patch.object(g, "git") as git, patch.object(g, "sync") as sync:
            g.post_commit()
            git.assert_called_once_with("update-ref", "refs/tags/dev-045", "a"*40, g.ZERO)
            sync.assert_called_once()
        with patch.object(g, "text", side_effect=["main", "b"*40, "in progress"]), \
             patch.object(g, "sync") as sync:
            g.post_commit()
            sync.assert_not_called()
        with patch.object(g, "text", return_value="feature"), patch.object(g, "sync") as sync:
            g.post_commit()
            sync.assert_not_called()


if __name__ == "__main__":
    unittest.main()
