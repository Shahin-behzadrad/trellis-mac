import os
import runpy
import tempfile
import unittest
import copy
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
        self.history = {"id": "i", "timelineItems": {"nodes": []}}
        self.lookups = []

        def api(q, **args):
            if "timelineItems" in q:
                self.lookups.append(args["ids"])
                return {"nodes": [self.history]}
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

    def test_update_dates_refresh_without_creating_edits(self):
        created = "2024-01-03T11:00:00Z"
        modified = "2025-03-01T10:00:00Z"
        board_edit = "2025-03-02T18:00:00Z"
        item = {
            "id": "item",
            "isArchived": False,
            "updatedAt": board_edit,
            "status": {"optionId": "t"},
            "area": {"name": "Docs"},
            "content": {
                "__typename": "Issue",
                "id": "i",
                "title": "First",
                "body": "Old",
                "number": 2,
                "assignees": {"nodes": [{"login": "alice"}]},
                "createdAt": created,
                "updatedAt": modified,
            },
        }
        before = self.read()["tasks"][0]
        self.r["item"] = self.gh.decode(item, self.g["options"])
        after = self.sync()
        self.assertEqual(after["remote"]["createdAt"], created)
        self.assertEqual(after["remote"]["updatedAt"], modified)
        self.assertEqual(after["remote"]["itemUpdatedAt"], board_edit)
        self.assertEqual(before["version"], after["version"])
        self.assertEqual(before["history"], after["history"])
        self.assertFalse(self.read().get("activity"))
        self.assertEqual(self.calls, [])

    def test_pr_controls_are_opt_in_and_respect_remote_moves(self):
        item = self.r["item"]
        item["meta"].update(
            kind="PullRequest",
            issueState="OPEN",
            pull={"review": "REVIEW_REQUIRED", "checks": "SUCCESS", "deployments": []},
        )
        before = self.sync()
        item["meta"]["pull"].update(review="CHANGES_REQUESTED", checks="FAILURE")
        self.assertEqual(self.sync()["status"], "todo")
        self.assertTrue(
            any("checks failed" in e["message"] for e in self.read()["activity"])
        )
        self.save(id=before["id"], handoff="local", privateNote="private", pinned=True)
        self.sync()
        self.assertEqual(self.calls, [])
        with self.m["locked"]() as db:
            self.m["get"](db["projects"], self.pid)["rules"] = "both"
        item["meta"]["pull"]["review"] = "APPROVED"
        self.sync()
        item["meta"]["pull"]["review"] = "CHANGES_REQUESTED"
        self.assertEqual(self.sync()["status"], "progress")
        item["status"] = "progress"
        self.sync()
        item["status"] = "waiting"
        item["meta"]["pull"]["deployments"] = [
            dict(at=self.m["now"](), environment="production", state="SUCCESS")
        ]
        self.assertEqual(self.sync()["status"], "waiting")
        self.assertEqual(self.calls, [])

    def test_successful_deploy_rule(self):
        item = self.r["item"]
        item["meta"].update(
            kind="PullRequest",
            issueState="MERGED",
            pull={"checks": "SUCCESS", "deployments": []},
        )
        self.sync()
        with self.m["locked"]() as db:
            self.m["get"](db["projects"], self.pid)["rules"] = "deploy"
        item["meta"]["pull"]["deployments"] = [
            dict(at=self.m["now"](), environment="production", state="SUCCESS")
        ]
        self.assertEqual(self.sync()["status"], "done")
        self.assertTrue(self.gh.pending(self.read()))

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

    def test_activity_attributes_each_change_to_its_actor(self):
        meta = self.r["item"]["meta"]
        meta.update(comments=[], issueState="OPEN")
        self.sync()
        now = self.m["now"]()
        self.r["item"].update(status="done", notes="Edited")
        meta.update(
            issueState="CLOSED",
            comments=[
                dict(
                    id="c", author={"login": "jules"}, viewerDidAuthor=False, body="OK"
                )
            ],
        )
        self.history["userContentEdits"] = {
            "nodes": [dict(editedAt=now, editor={"login": "andrew"})]
        }

        def moved(project, status, actor):
            return dict(
                __typename="ProjectV2ItemStatusChangedEvent",
                createdAt=now,
                project={"id": project},
                status=status,
                actor={"login": actor},
            )

        self.history["timelineItems"]["nodes"] = [
            moved("p", "Done", "sam"),
            moved("other", "Done", "other-user"),
            moved("p", "Todo", "former"),
            dict(__typename="ClosedEvent", createdAt=now, actor={"login": "andrew"}),
        ]
        (entry,) = self.m["sync_all"]()
        self.assertEqual(
            [x["actor"] for x in entry["parts"]],
            ["@andrew", "@sam", "@andrew", "@jules"],
        )
        self.assertEqual(self.read()["activity"][0], entry)
        self.sync()
        self.assertEqual(self.lookups, [["i"]])

    def test_activity_backfill_is_quiet_and_time_bounded(self):
        task = self.sync()
        with self.m["locked"]() as db:
            p = self.m["get"](db["projects"], self.pid)
            p["activity"] = [
                dict(
                    id="old",
                    at="2026-12-22T13:00:00+01:00",
                    task=task["id"],
                    unread=False,
                    message="Edited description",
                ),
                dict(
                    id="older",
                    at="2026-12-21T11:00:00+00:00",
                    task=task["id"],
                    unread=True,
                    message="Edited description",
                ),
            ]
        self.history["userContentEdits"] = {
            "nodes": [
                dict(editedAt="2026-12-22T12:05:00Z", editor={"login": "later"}),
                dict(editedAt="2026-12-22T11:59:27Z", editor={"login": "andrew"}),
            ]
        }
        self.assertEqual(self.m["sync_all"](), [])
        first, second = self.read()["activity"]
        self.assertFalse(first["unread"])
        self.assertEqual(first["parts"][0]["actor"], "@andrew")
        self.assertEqual(second["parts"][0]["actor"], "")
        self.assertTrue(second["unread"])

    def test_attribution_failure_does_not_block_sync(self):
        self.r["item"]["notes"] = "New"
        with patch.object(self.gh, "api", side_effect=ValueError("Unavailable")):
            self.assertEqual(self.sync()["notes"], "New")
        self.assertNotIn("parts", self.read()["activity"][0])
        self.assertEqual(self.m["sync_all"](), [])
        self.assertEqual(self.read()["activity"][0]["parts"][0]["actor"], "")

    def test_only_new_field_values_credit_the_creator(self):
        self.r["item"]["meta"]["fields"] = {}
        self.sync()
        self.r["item"]["initialFields"] = {"Gate": (self.m["now"](), "andrew")}
        self.r["item"]["meta"]["fields"]["Gate"] = "first"
        (event,) = self.m["sync_all"]()
        self.assertEqual(event["parts"][0]["actor"], "@andrew")
        self.r["item"]["initialFields"] = {}
        self.r["item"]["meta"]["fields"]["Gate"] = "later"
        (event,) = self.m["sync_all"]()
        self.assertEqual(event["parts"][0]["actor"], "")

    def test_item_creator_is_distinct_from_assignees(self):
        item = copy.deepcopy(self.r["item"])
        item["meta"].update(item="new", content="new", addedBy="andrew")
        self.r["new"] = item
        (entry,) = self.m["sync_all"]()
        self.assertEqual(
            entry["parts"], [{"message": "Added to board", "actor": "@andrew"}]
        )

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
