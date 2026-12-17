import os, runpy, tempfile, unittest, copy, json
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class Integration(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        with patch.dict(os.environ, TRELLIS_DATA=temp.name, HOME=temp.name):
            self.m = runpy.run_path(str(ROOT / "trellis"))
        self.gh = self.m["gh"]
        self.g = dict(
            id="p",
            field="status",
            options={"todo": "t", "progress": "p", "done": "d", "waiting": "w"},
            public=False,
            writable=True,
            title="Test",
            url="https://github.com/orgs/example/projects/1",
        )
        self.r = {
            "item": dict(
                meta=dict(
                    item="item",
                    kind="Issue",
                    content="i",
                    number=2,
                    assignees=["alice"],
                    url="",
                    area="Docs",
                ),
                marker="",
                title="First",
                notes="Old",
                status="todo",
                archived=False,
                owners="alice",
            )
        }
        self.calls = []

        def api(q, **args):
            self.calls.append((q, args))
            if "query($login" in q:
                return {"user": {"id": "actor"}}
            if "addProjectV2DraftIssue" in q:
                return {
                    "addProjectV2DraftIssue": {
                        "projectItem": {"id": "draft", "content": {"id": "new"}}
                    }
                }
            return {}

        for key, fn in [
            ("api", api),
            ("fetch", lambda _: (self.g, copy.deepcopy(self.r))),
            ("resolve", lambda _: self.g),
        ]:
            obj = patch.object(self.gh, key, fn)
            obj.start()
            self.addCleanup(obj.stop)
        with self.m["locked"]() as db:
            pr = self.m["project"](db, dict(name="Work"))
            self.m["save"](pr, dict(title="Local only"), "Test")
        self.pid = self.m["link"](dict(project=pr["id"], url="test", rev=1))

    def read(self):
        return self.m["get"](self.m["load"]()["projects"], self.pid)

    def save(self, **kwargs):
        with self.m["locked"]() as db:
            self.m["save"](self.m["get"](db["projects"], self.pid), kwargs, "Test")

    def sync(self):
        self.m["sync_all"]()
        p = self.read()
        self.assertFalse(p["github"]["error"], p["github"]["error"])
        return p["tasks"][0]

    def test_pull_and_disjoint_push(self):
        t = self.sync()
        self.assertEqual(self.calls, [])
        self.assertTrue(self.m["load"]()["projects"][1]["hidden"])
        self.save(id=t["id"], status="progress", title="Renamed", owners="alex")
        self.r["item"]["notes"] = "New description"
        t = self.sync()
        self.assertEqual(t["notes"], "New description")
        self.assertEqual(
            self.calls[1][1]["input"],
            {"id": "i", "title": "Renamed", "assigneeIds": ["actor"]},
        )
        self.assertEqual(
            self.calls[2][1]["input"]["value"], {"singleSelectOptionId": "p"}
        )

    def test_edit_while_fetching_preserves_remote_changes(self):
        t = self.sync()
        self.r["item"]["notes"] = "New description"

        def fetch(_):
            self.save(id=t["id"], status="progress")
            return self.g, copy.deepcopy(self.r)

        with patch.object(self.gh, "fetch", fetch):
            self.sync()
        result = self.sync()
        self.assertEqual(result["status"], "progress")
        self.assertEqual(result["notes"], "New description")
        self.assertEqual(len(self.calls), 1)
        self.assertIn("updateProjectV2ItemFieldValue", self.calls[0][0])

    def test_simultaneous_same_field_edit(self):
        t = self.sync()
        self.r["item"]["notes"] = "Remote"

        def fetch(_):
            self.save(id=t["id"], notes="Local")
            return self.g, copy.deepcopy(self.r)

        with patch.object(self.gh, "fetch", fetch):
            self.sync()
        result = self.sync()
        self.assertEqual(result["conflict"]["notes"], "Remote")
        self.assertEqual(result["notes"], "Local")
        self.assertFalse(self.calls)

    def test_conflict_and_resolution(self):
        t = self.sync()
        self.save(id=t["id"], notes="local")
        self.r["item"]["notes"] = "remote"
        result = self.sync()
        self.assertEqual(result["conflict"]["notes"], "remote")
        self.assertEqual(self.calls, [])
        self.m["git_control"](
            dict(
                op="resolve",
                project=self.pid,
                task=t["id"],
                version=result["version"],
                remote=result["conflict"],
                choice="remote",
            )
        )
        self.assertEqual(self.sync()["notes"], "remote")
        self.assertEqual(self.calls, [])

    def test_draft_and_private_files(self):
        self.save(title="Plan", notes="Next year", attach=[str(ROOT / "icon.png")])
        t = self.sync()
        self.assertEqual(t["remote"]["kind"], "DraftIssue")
        self.assertIn("addProjectV2DraftIssue", self.calls[0][0])
        self.assertNotIn("icon.png", str(self.calls))
        self.assertNotIn("Local only", str(self.calls))

    def test_archive_and_remove(self):
        t = self.sync()
        self.save(id=t["id"], archived=True)
        self.sync()
        self.assertIn("archiveProjectV2Item", self.calls[0][0])
        self.r = {}
        self.assertTrue(self.sync()["remote"]["removed"])

    def test_access_change_stops_writes(self):
        t = self.sync()
        self.save(id=t["id"], title="Private")
        self.g["public"] = True
        self.m["sync_all"]()
        self.assertTrue(self.read()["github"]["error"])
        self.assertEqual(self.calls, [])


if __name__ == "__main__":
    unittest.main()
