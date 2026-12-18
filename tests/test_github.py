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

    def test_discussion_refresh_without_replacing_edits(self):
        def comment(cid, mine=False):
            return dict(
                id=cid, body="Text", author={"login": "alex"}, viewerDidAuthor=mine
            )

        comments = [comment("old")]
        self.r["item"]["meta"]["comments"] = comments
        original = self.sync()
        self.assertFalse(self.read().get("activity"))
        comments.append(comment("self", True))
        self.sync()
        self.assertFalse(self.read().get("activity"))
        comments.append(comment("new"))
        changes = self.m["sync_all"]()
        self.assertEqual(len(changes), 1)
        self.assertIn("@alex commented", changes[0]["message"])
        task = self.sync()
        self.assertEqual(len(task["remote"]["comments"]), 3)
        self.assertEqual(task["version"], original["version"])
        self.assertEqual(len(self.read()["activity"]), 1)
        comments[-1]["body"] = "Changed"
        self.assertIn("edited", self.m["sync_all"]()[0]["message"])
        comments.pop()
        self.assertIn("removed", self.m["sync_all"]()[0]["message"])
        with patch("builtins.print"):
            self.m["ui"](dict(op="seen", project=self.pid, ids=[changes[0]["id"]]))
        self.assertFalse(self.read()["activity"][-1]["unread"])
        self.assertTrue(self.read()["activity"][0]["unread"])
        self.assertFalse(self.calls)

    def test_remote_activity_no_push_echo(self):
        task = self.sync()
        self.save(id=task["id"], status="progress")
        self.assertEqual(self.m["sync_all"](), [])
        self.r["item"]["status"] = "progress"
        self.assertEqual(self.m["sync_all"](), [])
        self.r["item"].update(status="done", notes="Edited", owners="pat")
        entries = self.m["sync_all"]()
        self.assertEqual(len(entries), 1)
        self.assertIn("In progress → Done", entries[0]["message"])
        self.assertIn("description", entries[0]["message"])
        self.assertIn("pat", entries[0]["message"])
        self.assertEqual(self.m["sync_all"](), [])
        self.g["title"] = "Board renamed"
        self.assertIn("Renamed board", self.m["sync_all"]()[0]["message"])
        self.r = {}
        self.assertIn("Removed", self.m["sync_all"]()[0]["message"])
        self.assertEqual(self.m["sync_all"](), [])

    def test_comment_pagination(self):
        def page(ids, more):
            return dict(
                nodes=[{"id": i} for i in ids],
                totalCount=3,
                pageInfo=dict(hasNextPage=more, endCursor="cursor"),
            )

        with patch.object(
            self.gh, "api", return_value={"node": {"comments": page([3], False)}}
        ) as api:
            thread = self.gh.discussion(dict(id="issue", comments=page([1, 2], True)))
            self.assertEqual([c["id"] for c in thread], [1, 2, 3])
            self.assertEqual(api.call_args.kwargs["cursor"], "cursor")

    def test_access_change_stops_writes(self):
        t = self.sync()
        self.save(id=t["id"], title="Private")
        self.g["public"] = True
        self.m["sync_all"]()
        self.assertTrue(self.read()["github"]["error"])
        self.assertEqual(self.calls, [])


if __name__ == "__main__":
    unittest.main()
