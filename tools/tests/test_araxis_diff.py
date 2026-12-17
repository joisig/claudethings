"""End-to-end tests of araxis-diff and araxis-diff-listen, with a fake Araxis.

python3 -m unittest discover tools/tests
"""

import os
import pathlib
import shutil
import socket
import subprocess
import tempfile
import unittest

TOOLS = pathlib.Path(__file__).resolve().parent.parent

# (Git makes the right side of an unstaged diff out of symlinks into the working tree.)
# Records its arguments and the contents of both folders, then edits the right side.
FAKE_COMPARE = """#!/bin/bash
{ echo "$1 $2"; (cd "$3" && grep -H . ./*); echo ==; (cd "$4" && grep -H . ./*); } > "$FAKE_OUT" 2>/dev/null
[ -z "$FAKE_EDIT" ] || echo edited > "$4/a b.txt"
exit "${FAKE_STATUS:-0}"
"""


class AraxisDiffTest(unittest.TestCase):
    def setUp(self):
        # Short path: a unix socket path has a limit of about 100 characters.
        self.dir = pathlib.Path(tempfile.mkdtemp(prefix="axd", dir="/tmp")).resolve()
        self.addCleanup(shutil.rmtree, self.dir)
        self.repo = self.dir / "repo"
        self.repo.mkdir()
        self.out = self.dir / "out"
        compare = self.dir / "compare"
        compare.write_text(FAKE_COMPARE)
        compare.chmod(0o755)
        self.env = dict(
            os.environ,
            ARAXIS_DIFF_SOCKET=str(self.dir / "s"),
            ARAXIS_DIFF_COMPARE=str(compare),
            ARAXIS_DIFF_FORCE_LISTENER="1",
            FAKE_OUT=str(self.out),
        )
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "t")
        self.git("config", "user.email", "t@example.com")
        (self.repo / "a b.txt").write_text("old\n")
        self.git("add", ".")
        self.git("commit", "-qm", "one")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.repo, check=True)

    def listen(self, **env):
        p = subprocess.Popen(
            [TOOLS / "araxis-diff-listen"], env={**self.env, **env},
            stdout=subprocess.PIPE, text=True,
        )
        self.addCleanup(p.stdout.close)
        self.addCleanup(p.wait)
        self.addCleanup(p.kill)
        self.assertIn("listening", p.stdout.readline())
        return p

    def diff(self, *args, cwd=None):
        return subprocess.run(
            [TOOLS / "araxis-diff", *args], cwd=cwd or self.repo, env=self.env,
            capture_output=True, text=True, timeout=20,
        )

    def test_unstaged_staged_and_range(self):
        self.listen()
        f = self.repo / "a b.txt"
        f.write_text("staged\n")
        self.git("add", ".")
        f.write_text("unstaged\n")

        self.assertEqual(self.diff().returncode, 0)
        self.assertEqual(self.out.read_text(), "-wait -2\n./a b.txt:staged\n==\n./a b.txt:unstaged\n")
        self.assertEqual(self.diff("--staged").returncode, 0)
        self.assertEqual(self.out.read_text(), "-wait -2\n./a b.txt:old\n==\n./a b.txt:staged\n")
        self.git("commit", "-qam", "two")
        self.assertEqual(self.diff("HEAD~1...HEAD", "--", "a b.txt").returncode, 0)
        self.assertEqual(self.out.read_text(), "-wait -2\n./a b.txt:old\n==\n./a b.txt:unstaged\n")

    def test_worktree_and_subfolder(self):
        self.listen()
        self.git("worktree", "add", "-q", "../wt")
        sub = self.dir / "wt" / "sub"
        sub.mkdir()
        (self.dir / "wt" / "a b.txt").write_text("in wt\n")
        self.assertEqual(self.diff(cwd=sub).returncode, 0)
        self.assertIn("in wt", self.out.read_text())

    def test_edit_in_araxis_reaches_the_working_tree(self):
        self.listen(FAKE_EDIT="1")
        (self.repo / "a b.txt").write_text("new\n")
        self.assertEqual(self.diff().returncode, 0)
        self.assertEqual((self.repo / "a b.txt").read_text(), "edited\n")

    def test_untracked_files_are_named_and_intent_to_add_shows_them(self):
        self.listen()
        (self.repo / "new.txt").write_text("brand new\n")
        r = self.diff()
        self.assertIn("nothing to show", r.stdout)
        self.assertIn("new.txt", r.stderr)
        self.assertFalse(self.out.exists())
        self.assertIn("new.txt", self.diff("--", "new.txt").stderr)
        for args in (["--staged"], ["HEAD"], ["--", "a b.txt"]):
            self.assertNotIn("new.txt", self.diff(*args).stderr)
        self.git("add", "-N", "new.txt")
        self.assertEqual(self.diff().returncode, 0)
        self.assertIn("brand new", self.out.read_text())

    def test_araxis_failure_is_reported(self):
        self.listen(FAKE_STATUS="3")
        (self.repo / "a b.txt").write_text("new\n")
        self.assertNotEqual(self.diff().returncode, 0)

    def test_direct_mode_outside_the_sandbox(self):
        del self.env["ARAXIS_DIFF_FORCE_LISTENER"]
        (self.repo / "a b.txt").write_text("new\n")
        self.assertEqual(self.diff().returncode, 0)
        self.assertEqual(self.out.read_text(), "-wait -2\n./a b.txt:old\n==\n./a b.txt:new\n")
        self.env["FAKE_STATUS"] = "3"
        self.assertNotEqual(self.diff().returncode, 0)

    def test_no_listener(self):
        (self.repo / "a b.txt").write_text("new\n")
        r = self.diff()
        self.assertEqual(r.returncode, 2)
        self.assertIn("listener is not running", r.stderr)

    def test_git_options_are_refused(self):
        r = self.diff("--extcmd=touch /tmp/x")
        self.assertEqual(r.returncode, 2)
        self.assertIn("unknown option", r.stderr)

    def test_listener_refuses_what_is_not_a_git_difftool_pair(self):
        self.listen()
        real, linked = self.dir / "git-difftool.aaaaaa", self.dir / "git-difftool.bbbbbb"
        for folder in (real / "left", real / "right", linked / "left"):
            folder.mkdir(parents=True)
        (linked / "right").symlink_to("/private/etc")
        for left, right in (
            ("-merge", "/tmp"),
            ("/tmp", "/private/etc"),
            (real / "left", ""),
            (real / "left", "/private/etc"),
            (real / "left", linked / "left"),
            (linked / "left", linked / "right"),
            (self.dir / "git-difftool.cccccc/left", self.dir / "git-difftool.cccccc/right"),
        ):
            request = f"{left}\n{right}\n".encode()
            with socket.socket(socket.AF_UNIX) as s:
                s.settimeout(10)
                s.connect(self.env["ARAXIS_DIFF_SOCKET"])
                s.sendall(request)
                s.shutdown(socket.SHUT_WR)
                self.assertEqual(s.recv(10), b"2\n")
        self.assertFalse(self.out.exists())

    def test_second_listener_leaves_and_stale_socket_is_replaced(self):
        first = self.listen()
        second = subprocess.run(
            [TOOLS / "araxis-diff-listen"], env=self.env, capture_output=True, text=True, timeout=10
        )
        self.assertIn("another listener", second.stdout)
        first.kill()
        first.wait()
        self.assertTrue(os.path.exists(self.env["ARAXIS_DIFF_SOCKET"]))
        self.listen()

    def test_listener_never_deletes_a_file_that_is_not_a_socket(self):
        (self.dir / "s").write_text("precious")
        r = subprocess.run(
            [TOOLS / "araxis-diff-listen"], env=self.env, capture_output=True, text=True, timeout=10
        )
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual((self.dir / "s").read_text(), "precious")


if __name__ == "__main__":
    unittest.main()
