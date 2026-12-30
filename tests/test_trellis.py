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

    def hook(self, p, *args):
        r = self.call("hook", *args, data={"cwd": str(p)})
        return r and r["hookSpecificOutput"]["additionalContext"]

    def test_release_import_and_recovery(self):
        before = self.ui(op="read")
        self.assertNotIn("preview", before)
        sources = self.ui(op="sources")
        self.assertEqual(sources["rev"], before["rev"])
        project = before["projects"][-1]
        self.assertEqual(sources["sources"][-1]["id"], project["id"])
        copy = self.ui(op="snapshot", source=project["id"])["projects"][-1]
        self.assertNotEqual(copy["id"], project["id"])
        self.assertFalse(copy["path"])
        recovered = self.ui(op="recover", project=project["id"], backup="previous.json")
        self.assertNotIn("github", recovered["projects"][-1])
        self.assertEqual(recovered["projects"][:2], before["projects"])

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

    def test_claude_accounts_follow_project_and_scope_hook(self):
        cli_dir = self.home / "bin"
        cli_dir.mkdir()
        claude = cli_dir / "claude"
        claude.write_text(
            "#!/usr/bin/python3 -I\n"
            "import json, os, sys\n"
            "print(json.dumps(dict(cwd=os.getcwd(), args=sys.argv[1:], "
            "config=os.getenv('CLAUDE_CONFIG_DIR'), key=os.getenv('ANTHROPIC_API_KEY'))))\n"
        )
        claude.chmod(0o700)
        self.env.update(PATH=str(cli_dir), ANTHROPIC_API_KEY="shell-key")
        default = self.call("claude")
        self.assertIsNone(default["config"])
        self.assertEqual(default["key"], "shell-key")

        executable = self.home / "Applications/Trellis.app/Contents/Resources/trellis"
        executable.parent.mkdir(parents=True)
        shutil.copyfile(TOOL, executable)
        self.ui(op="connection", enabled=True)
        self.ui(op="claudeProfile", name="Personal")
        self.assertIn("already in use", self.ui(op="claudeProfile", name="personal")["error"])
        data = self.ui(op="claudeProfile", name="Work")
        personal, work = [profile["id"] for profile in data["claudeProfiles"]]
        a = data["projects"][1]
        self.ui(op="project", id=a["id"], rev=data["rev"], name=a["name"],
                path=a["path"], claudeProfile=personal)
        folder_b = self.home / "Project B's folder"
        folder_c = self.home / "Project C"
        folder_b.mkdir()
        folder_c.mkdir()
        data = self.ui(op="project", name="B", path=str(folder_b), claudeProfile=personal)
        b = data["projects"][-1]
        data = self.ui(op="project", name="C", path=str(folder_c), claudeProfile=work)
        c = data["projects"][-1]

        started_a = self.call("claude", "--", "--continue")
        started_b = self.call("claude", "--project", b["id"])
        started_c = self.call("claude", "--project", c["id"])
        self.assertEqual(started_a["cwd"], str(self.repo))
        self.assertEqual(started_a["args"], ["--continue"])
        self.assertIsNone(started_a["key"])
        self.assertEqual(started_b["config"], started_a["config"])
        self.assertEqual(started_b["cwd"], str(folder_b))
        self.assertEqual(started_c["cwd"], str(folder_c))
        self.assertNotEqual(started_c["config"], started_a["config"])
        self.assertTrue((Path(started_c["config"]) / "settings.json").is_file())
        self.assertIsNone(self.hook(self.repo))
        self.env["CLAUDE_CONFIG_DIR"] = started_a["config"]
        self.assertIn("Trellis project board for", self.hook(self.repo, personal))
        self.assertIn('"B"', self.hook(folder_b, personal))
        self.assertIsNone(self.hook(folder_c, personal))
        self.assertIsNone(self.hook(folder_c, work))
        self.env["CLAUDE_CONFIG_DIR"] = started_c["config"]
        self.assertIn('"C"', self.hook(folder_c, work))
        self.env.pop("CLAUDE_CONFIG_DIR")
        self.assertIn('"C"', self.hook(folder_c, work))
        self.ui(op="connection", enabled=False)
        self.assertIsNone(self.hook(folder_c, work))
        self.call("claude", "--project", c["id"])
        settings = json.loads((Path(started_c["config"]) / "settings.json").read_text())
        self.assertEqual(settings["hooks"]["SessionStart"], [])

    def test_concurrent_writes(self):
        with concurrent.futures.ThreadPoolExecutor(5) as tasks:
            list(tasks.map(lambda i: self.call("add", "Task " + str(i)), range(12)))
        self.assertEqual(len(self.call("list")), 12)

    def test_project_picture_survives_other_edits_and_can_be_removed(self):
        picture = (
            "iVBORw0KGgoAAAANSUhEUgAAAGAAAABgCAYAAADimHc4AAAAO0lEQVR4nO3BMQEAAADCoPVP"
            "bQhfoAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAgNcAkGAAAR9NKNUAAAAASUVORK5CYII="
        )
        data = self.ui(op="read")
        project = next(p for p in data["projects"] if p["name"] == "Sample")
        request = dict(op="project", id=project["id"], name="Sample", path=str(self.repo))
        updated = self.ui(**request, rev=data["rev"], picture=picture)
        self.assertEqual(updated["projects"][1]["picture"], picture)
        invalid = self.ui(**request, rev=updated["rev"], picture="<svg>")
        self.assertEqual(invalid["error"], "Invalid project picture")
        archived = self.ui(**request, rev=updated["rev"], hidden=True)
        self.assertEqual(archived["projects"][1]["picture"], picture)
        restored = self.ui(**request, rev=archived["rev"], picture="")
        self.assertNotIn("picture", restored["projects"][1])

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
