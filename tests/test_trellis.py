"""Integration tests use a disposable home, including Claude settings."""

import concurrent.futures
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

TOOL = Path(__file__).resolve().parents[1] / "trellis"


class TrellisTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.repo = self.home / "Sample repo"
        self.repo.mkdir()
        self.env = dict(
            os.environ, HOME=str(self.home), TRELLIS_DATA=str(self.home / "data")
        )
        self.ui(op="project", path=str(self.repo), name="Sample")

    def call(self, *args, data=None, fail=False):
        r = subprocess.run(
            [TOOL, *args],
            input=json.dumps(data),
            env=self.env,
            cwd=self.repo,
            text=True,
            capture_output=True,
        )
        if fail:
            self.assertNotEqual(r.returncode, 0)
            return
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout) if r.stdout else None

    def ui(self, **kwargs):
        return self.call("ui", data=kwargs)

    def hook(self, p):
        r = self.call("hook", data={"cwd": str(p)})
        return r and r["hookSpecificOutput"]["additionalContext"]

    def test_scope_and_history(self):
        todo = self.call(
            "add", "Launch photos", "--date", "2031-02-10", "--notes", "Private detail"
        )
        self.assertIn("2031-02-10", self.hook(self.repo / "nested"))
        self.assertNotIn("Private detail", self.hook(self.repo))
        self.assertIsNone(self.hook(str(self.repo) + "-other"))
        inner = self.repo / "nested"
        inner.mkdir()
        self.ui(op="project", name="Inner", path=str(inner))
        self.assertNotIn("Launch photos", self.hook(inner))
        self.assertNotIn("Orbit Studio", self.hook(self.repo))
        self.call("update", todo["id"], "--status", "waiting", fail=True)
        self.call("update", todo["id"], "--status", "blocked", fail=True)
        self.call(
            "update",
            todo["id"],
            "--status",
            "waiting",
            "--person",
            "Lee",
            "--reason",
            "Review",
        )
        self.assertIn("Lee", self.hook(self.repo))
        self.call("update", todo["id"], "--version", "1", "--status", "done", fail=True)
        t = self.call("update", todo["id"], "--status", "done")
        self.assertEqual(t["history"][1]["reason"], "Review")
        self.assertEqual(t["person"], "")
        self.assertEqual(t["notes"], "Private detail")
        p = self.ui(op="read")["projects"][1]
        self.ui(op="save", project=p["id"], task={"id": t["id"], "archived": True})
        self.assertNotIn("Launch photos", self.hook(self.repo))

    def test_merge_and_remove(self):
        executable = self.home / "Applications/Trellis.app/Contents/Resources/trellis"
        executable.parent.mkdir(parents=True)
        shutil.copyfile(TOOL, executable)
        settings = self.home / ".claude/settings.json"
        settings.parent.mkdir()
        initial = {
            "hooks": {
                "SessionStart": [
                    {"hooks": [{"type": "command", "command": "echo hello"}]}
                ]
            },
            "theme": "dark",
        }
        settings.write_text(json.dumps(initial))
        for _ in range(2):
            self.assertTrue(self.ui(op="connection", enabled=True)["hook"])
        self.assertEqual(
            len(json.loads(settings.read_text())["hooks"]["SessionStart"]), 2
        )
        self.assertFalse(self.ui(op="connection", enabled=False)["hook"])
        self.assertEqual(json.loads(settings.read_text()), initial)

    def test_concurrent_writes(self):
        with concurrent.futures.ThreadPoolExecutor(5) as tasks:
            list(tasks.map(lambda i: self.call("add", "Task " + str(i)), range(12)))
        self.assertEqual(len(self.call("list")), 12)

    def test_attachments(self):
        image = self.repo / "my screenshot.png"
        document = self.repo / "case notes.txt"
        image.write_bytes((TOOL.parent / "icon.png").read_bytes())
        document.write_text("test data")
        card = self.call("add", "Design", "--attach", str(image))
        result = self.call("attach", card["id"], document.name, image.name)
        self.assertEqual(len(result["attachments"]), 3)
        copies = [Path(x["path"]) for x in result["attachments"]]
        self.assertEqual(len(set(copies)), 3)
        self.assertEqual(copies[0].read_bytes(), image.read_bytes())
        image.unlink()
        document.write_text("edited")
        self.assertEqual(copies[1].read_text(), "test data")
        self.assertNotIn(document.name, self.hook(self.repo))
        self.assertNotIn("test data", self.hook(self.repo))
        self.call("attach", card["id"], document.name, "missing.pdf", fail=True)
        self.call("attach", card["id"], str(self.repo), fail=True)
        self.assertEqual(len(self.call("show", card["id"])["attachments"]), 3)
        after = self.call("detach", card["id"], result["attachments"][0]["id"])
        self.assertEqual(len(after["attachments"]), 2)
        self.assertTrue(copies[0].exists())
        self.assertTrue(document.is_file())
        self.call("update", card["id"], "--status", "staging")
        self.assertEqual(len(self.call("show", card["id"])["attachments"]), 2)
        other = self.repo / "child"
        other.mkdir()
        self.ui(op="project", path=str(other), name="Other")
        self.repo = other
        self.call("show", card["id"], fail=True)
        self.call("attach", card["id"], str(document), fail=True)

    def test_example(self):
        demo = self.ui(op="read")["projects"][0]
        self.assertTrue(demo["demo"])
        self.assertEqual(demo["path"], "")
        self.assertEqual(len(demo["tasks"]), 15)
        self.assertEqual(self.call("list"), [])


if __name__ == "__main__":
    unittest.main()
