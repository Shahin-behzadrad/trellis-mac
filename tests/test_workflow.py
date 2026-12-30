"""Exercise the actual CLI, Git worktrees and local store without touching user data."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

TOOL = Path(__file__).resolve().parents[1] / "trellis"


class WorkspaceTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        home = Path(temporary.name).resolve()
        self.repo = home / "Developer's repo"
        self.repo.mkdir()
        self.env = dict(
            os.environ,
            HOME=str(home),
            TRELLIS_DATA=str(home / "data"),
            GIT_CONFIG_NOSYSTEM="1",
        )
        self.p = self.ui(op="project", path=str(self.repo), name="Sample")["projects"][
            -1
        ]["id"]
        self.t = self.cli("add", "Feature")["id"]

    def cli(self, *args, body=None, cwd=None, fail=False):
        result = subprocess.run(
            [TOOL, *args],
            text=True,
            env=self.env,
            cwd=cwd or self.repo,
            input=body,
            capture_output=True,
        )
        if fail:
            self.assertNotEqual(result.returncode, 0)
            return result.stderr
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def ui(self, **kwargs):
        return self.cli("ui", body=json.dumps(kwargs))

    def git(self, *args):
        return subprocess.check_output(
            ["/usr/bin/git", *args], cwd=self.repo, env=self.env, text=True
        ).strip()

    def init(self):
        self.git("init", "-b", "main")
        self.git(
            "-c",
            "user.name=Tester",
            "-c",
            "user.email=test@example.org",
            "commit",
            "--allow-empty",
            "-m",
            "Start",
        )

    def test_resume_blocked(self):
        self.init()
        self.cli("start", self.t)
        self.cli(
            "update", self.t, "--status", "blocked", "--reason", "Waiting for access"
        )
        item = self.cli("resume", self.t)
        self.assertEqual(
            (item["status"], item["reason"]), ("blocked", "Waiting for access")
        )

    def test_worktree(self):
        self.init()
        (self.repo / "untracked").write_text("keep this")
        error = self.cli(
            "start", self.t, "--mode", "new", "--branch", "feat/test", fail=True
        )
        self.assertIn("stash", error)
        self.assertEqual(self.cli("show", self.t)["status"], "todo")
        launch = self.ui(
            op="work",
            project=self.p,
            id=self.t,
            version=1,
            mode="tree",
            branch="feat/test",
        )["launch"]
        tree = Path(launch["folder"])
        self.assertTrue(tree.is_dir())
        self.assertEqual(self.git("branch", "--show-current"), "main")
        row = self.cli("checkpoint", self.t, "--note", "Next: test", cwd=tree)
        self.assertEqual(row["branch"], "feat/test")
        self.assertEqual(row["checkpoints"][0]["text"], "Next: test")
        self.assertEqual(self.cli("resume", self.t)["worktree"], str(tree))
        self.assertEqual(self.cli("finish", self.t)["status"], "done")
        self.assertEqual((self.repo / "untracked").read_text(), "keep this")

    def test_branch_and_version_guards(self):
        self.init()
        self.cli("start", self.t, "--mode", "new", "--branch", "bad..branch", fail=True)
        self.cli("start", self.t, "--mode", "new", "--branch", "task/fix")
        self.git("switch", "main")
        self.cli("resume", self.t, fail=True)
        self.cli(
            "start",
            self.t,
            "--version",
            "1",
            "--mode",
            "switch",
            "--branch",
            "task/fix",
            fail=True,
        )
        self.assertEqual(self.git("branch", "--show-current"), "main")

    def test_inbox_and_local_fields(self):
        data = self.ui(op="capture", task=dict(title="Capture"))
        inbox = data["projects"][-1]
        self.assertTrue(inbox["inbox"])
        self.assertNotIn("github", inbox)
        other = self.cli("add", "Other")["id"]
        self.ui(
            op="save",
            project=self.p,
            task={
                "id": self.t,
                "depends": other,
                "repeat": "weekly",
                "privateNote": "secret",
                "pinned": True,
                "checklist": "- [x] Test",
            },
        )
        self.assertIn(
            "error",
            self.ui(op="save", project=self.p, task={"id": other, "depends": self.t}),
        )
        self.assertNotIn("secret", json.dumps(self.cli("list")))
        finished = self.cli("finish", self.t)
        upcoming = self.cli("show", finished["repeated"])
        self.assertEqual(upcoming["status"], "todo")
        self.assertEqual(upcoming["checklist"], "- [ ] Test")
        self.assertNotIn("pinned", finished)
        self.assertNotIn("privateNote", upcoming)

    def test_mcp_scope_and_assistant_context(self):
        self.ui(
            op="save", project=self.p, task={"id": self.t, "privateNote": "never share"}
        )
        request = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "checkpoint",
                "arguments": {"id": self.t, "note": "Next: verify"},
            },
        }
        self.assertIn("result", self.cli("mcp", body=json.dumps(request) + "\n"))
        request["params"] = {"name": "show_task", "arguments": {"id": self.t}}
        result = self.cli("mcp", body=json.dumps(request) + "\n")
        self.assertNotIn("never share", json.dumps(result))
        self.assertIn("Next: verify", json.dumps(result))
        self.cli("start", self.t)
        stub = self.repo.parent / "codex"
        stub.write_text(
            "#!/usr/bin/python3 -I\nimport json,sys,os\nprint(json.dumps([os.getcwd(),sys.argv[1]]))\n"
        )
        stub.chmod(0o700)
        self.env["PATH"] = str(stub.parent)
        cwd, prompt = self.cli("assist", self.p, self.t, "codex")
        self.assertEqual(cwd, str(self.repo))
        self.assertIn("Next: verify", prompt)
        self.assertNotIn("never share", prompt)

    def test_atomic_batch(self):
        data = self.ui(
            op="batch",
            project=self.p,
            tasks=[
                dict(id=self.t, version=1, status="done"),
                dict(id="invalid", version=1, status="done"),
            ],
        )
        self.assertIn("error", data)
        self.assertEqual(self.cli("show", self.t)["status"], "todo")


if __name__ == "__main__":
    unittest.main()
