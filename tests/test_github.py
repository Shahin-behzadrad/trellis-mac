import os
import runpy
import subprocess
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
        self.request = self.gh.api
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

    def test_choose_text_keeps_remote_status(self):
        t = self.sync()
        self.save(id=t["id"], notes="My edit")
        self.r["item"].update(notes="Their edit", status="progress")
        t = self.sync()
        self.assertEqual(t["conflictKeys"], ["notes"])
        self.m["git_control"](
            dict(
                op="resolve",
                project=self.pid,
                task=t["id"],
                version=t["version"],
                remote=t["conflict"],
                choices={"notes": "local"},
            )
        )
        result = self.sync()
        self.assertEqual(result["status"], "progress")
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.bodies(), ["My edit"])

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

    def test_remote_move_keeps_an_explanation(self):
        t = self.sync()
        self.save(id=t["id"], reason="Built and tested")
        self.r["item"]["status"] = "done"
        t = self.sync()
        self.assertEqual((t["status"], t["reason"]), ("done", "Built and tested"))
        # A reason for waiting says nothing about the next status.
        self.save(id=t["id"], status="waiting", person="Alex", reason="Needs a reply")
        self.sync()
        self.r["item"]["status"] = "waiting"
        self.sync()
        self.r["item"]["status"] = "progress"
        t = self.sync()
        self.assertEqual((t["status"], t["reason"]), ("progress", ""))

    def test_local_move_keeps_an_explanation(self):
        t = self.sync()
        self.save(id=t["id"], reason="Half done")
        self.save(id=t["id"], status="progress")
        t = self.read()["tasks"][0]
        self.assertEqual(t["reason"], "Half done")
        with self.assertRaisesRegex(ValueError, "Add the reason"):
            self.save(id=t["id"], status="waiting", person="Alex")
        self.save(id=t["id"], status="waiting", person="Alex", reason="Reply")
        self.save(id=t["id"], status="done")
        self.assertEqual(self.read()["tasks"][0]["reason"], "")

    def share(self, value):
        with self.m["locked"]() as db:
            p = self.m["get"](db["projects"], self.pid)
            self.m["project"](db, dict(id=p["id"], name=p["name"], shareReasons=value))

    def draft(self):
        self.r["item"]["meta"]["kind"] = "DraftIssue"
        self.r["item"]["marker"] = "0123456789"

    def bodies(self):
        return [
            a["input"]["body"] for _, a in self.calls if "body" in a.get("input", {})
        ]

    def publish(self):
        """Give GitHub the last body Trellis sent, the way a fetch decodes it."""
        self.r["item"].update(self.gh.split(self.bodies()[-1]))

    def test_reasons_stay_private_unless_shared(self):
        self.draft()
        t = self.sync()
        self.save(id=t["id"], reason="Private")
        self.assertFalse(self.gh.pending(self.read()))
        self.sync()
        self.save(id=t["id"], notes="Shared text")
        self.sync()
        self.assertNotIn("Private", str(self.calls))

    def test_shared_reasons_follow_the_card(self):
        self.draft()
        t = self.sync()
        self.save(id=t["id"], reason="Built. Next: review")
        self.share("on")
        self.assertTrue(self.gh.pending(self.read()))
        t = self.sync()
        self.assertIn("Built. Next: review", self.bodies()[-1])
        self.assertTrue(self.bodies()[-1].startswith("Old\n\n"))
        self.assertTrue(self.bodies()[-1].endswith("<!-- trellis-card:0123456789 -->"))
        self.assertFalse(self.gh.pending(self.read()))
        self.publish()
        self.assertEqual(self.r["item"]["notes"], "Old")
        self.assertEqual(self.r["item"]["marker"], "0123456789")
        # No echo, no notification, and no repeated writes.
        self.assertEqual(self.m["sync_all"](), [])
        self.assertEqual(len(self.bodies()), 1)
        # Editing the description leaves the shared reason in place.
        self.save(id=t["id"], notes="New")
        self.sync()
        self.assertIn("Built. Next: review", self.bodies()[-1])
        self.publish()
        self.assertEqual(self.r["item"]["notes"], "New")
        # A new reason keeps a description edited on GitHub meanwhile.
        self.r["item"]["notes"] = "Remote"
        self.save(id=t["id"], reason="Reviewed")
        self.assertEqual(self.sync()["notes"], "Remote")
        self.assertTrue(self.bodies()[-1].startswith("Remote\n\n"))
        self.assertIn("Reviewed", self.bodies()[-1])
        self.assertNotIn("Built", self.bodies()[-1])
        self.publish()
        # Switching it off takes the text back.
        self.share("off")
        self.assertTrue(self.gh.pending(self.read()))
        self.sync()
        self.assertEqual(
            self.bodies()[-1], "Remote\n\n<!-- trellis-card:0123456789 -->"
        )
        self.assertFalse(self.gh.pending(self.read()))

    def test_another_persons_shared_reason_is_left_alone(self):
        self.draft()
        self.r["item"]["shared"] = "From Alex"
        t = self.sync()
        self.share("on")
        self.sync()
        self.assertEqual(self.calls, [])
        self.save(id=t["id"], notes="Edited")
        self.sync()
        self.assertIn("From Alex", self.bodies()[-1])

    def test_issue_descriptions_never_receive_reasons(self):
        t = self.sync()
        self.share("on")
        self.save(id=t["id"], reason="Private")
        self.assertFalse(self.gh.pending(self.read()))
        self.sync()
        self.assertEqual(self.calls, [])

    def test_backlog_waits_for_board_before_creating_draft(self):
        self.save(title="Plan", backlog=True)
        self.sync()
        self.assertFalse(self.calls)
        self.assertFalse(self.gh.pending(self.read()))
        task = next(t for t in self.read()["tasks"] if t["title"] == "Plan")
        self.save(id=task["id"], notes="Still planning")
        self.sync()
        self.assertFalse(self.calls)
        self.save(id=task["id"], backlog=False)
        self.assertTrue(self.gh.pending(self.read()))
        self.sync()
        self.sync()
        self.assertEqual(
            len([q for q, _ in self.calls if "addProjectV2DraftIssue" in q]), 1
        )

    def test_shared_item_stays_linked_when_returned_to_backlog(self):
        task = self.sync()
        self.save(id=task["id"], backlog=True)
        self.r["item"]["title"] = "New name"
        self.sync()
        t = self.read()["tasks"][0]
        self.assertEqual(
            (t["title"], t["backlog"], t["remote"]["item"]), ("New name", True, "item")
        )
        self.assertFalse(self.calls)

    def test_workflow_switch_does_not_publish_future_sprint(self):
        with self.m["locked"]() as db:
            p = self.m["get"](db["projects"], self.pid)
            p.update(mode="scrum", sprints=[dict(name="Next", state="planned", id="s")])
        self.save(title="Future", sprint="Next")
        for mode in ("kanban", "scrum"):
            with self.m["locked"]() as db:
                self.m["sprints"].mode(self.m["get"](db["projects"], self.pid), mode)
            self.sync()
            self.assertFalse(self.calls)
            self.assertFalse(self.gh.pending(self.read()))
            task = next(t for t in self.read()["tasks"] if t["title"] == "Future")
            self.assertEqual(task["sprint"], "Next")
            self.assertEqual(task["backlog"], mode == "kanban")
        with self.assertRaises(ValueError):
            self.m["sprints"].mode(self.read(), "personal")

    def test_planned_sprint_waits_until_active(self):
        with self.m["locked"]() as db:
            p = self.m["get"](db["projects"], self.pid)
            p.update(mode="scrum", sprints=[dict(name="Next", state="planned", id="s")])
        self.save(title="Unscheduled")
        self.save(title="Future", sprint="Next")
        self.sync()
        self.assertFalse(self.calls)
        self.assertFalse(self.gh.pending(self.read()))
        with self.m["locked"]() as db:
            self.m["sprints"].manage(
                self.m["get"](db["projects"], self.pid), dict(action="start", id="s")
            )
        self.sync()
        self.assertEqual(
            len([q for q, _ in self.calls if "addProjectV2DraftIssue" in q]), 1
        )
        self.assertFalse(
            next(t for t in self.read()["tasks"] if t["title"] == "Unscheduled").get(
                "remote"
            )
        )

    def test_new_draft_shares_its_reason(self):
        self.share("on")
        self.save(title="Plan", notes="Next year", reason="Waits for budget")
        self.sync()
        self.assertIn("Waits for budget", self.bodies()[-1])
        self.assertTrue(self.bodies()[-1].startswith("Next year\n\n"))

    def test_new_card_survives_a_slow_github_listing(self):
        with self.m["locked"]() as db:
            p = self.m["get"](db["projects"], self.pid)
            ident = self.m["save"](p, dict(title="Plan"), "Test")["id"]
        self.sync()
        find = lambda: self.m["get"](self.read()["tasks"], ident)
        self.save(id=ident, notes="Edited at once")
        self.sync()
        self.assertFalse(find()["archived"])
        self.assertFalse(find()["remote"].get("removed"))
        self.assertTrue(self.gh.pending(self.read()))
        created = [q for q, _ in self.calls if "addProjectV2DraftIssue" in q]
        self.assertEqual(len(created), 1)
        # Still missing long after it was created: it really was deleted.
        with self.m["locked"]() as db:
            t = self.m["get"](self.m["get"](db["projects"], self.pid)["tasks"], ident)
            t["remote"]["sentAt"] = "2026-01-01T00:00:00+00:00"
        self.sync()
        self.assertTrue(find()["remote"]["removed"])

    def test_card_that_returns_is_not_archived_on_github(self):
        t = self.sync()
        rows, self.r = self.r, {}
        self.assertTrue(self.sync()["archived"])
        self.r = rows
        t = self.sync()
        self.assertFalse(t["archived"])
        self.assertFalse(t["remote"].get("removed"))
        self.sync()
        self.assertEqual(self.calls, [])

    def test_one_rejected_card_does_not_stop_the_board(self):
        t = self.sync()
        api = self.gh.api

        def reject(q, **args):
            if "query($login" in q:
                raise ValueError("Could not resolve to a User")
            return api(q, **args)

        with self.m["locked"]() as db:
            p = self.m["get"](db["projects"], self.pid)
            bad = self.m["save"](p, dict(title="Typo", owners="nobody"), "Test")["id"]
        self.r["item"]["notes"] = "Remote"
        self.save(id=t["id"], status="progress")
        with patch.object(self.gh, "api", reject):
            self.m["sync_all"]()
            error = self.read()["github"]["error"]
            self.r["item"]["status"] = "progress"
            self.m["sync_all"]()
        self.assertIn("Typo: Could not resolve", error)
        p = self.read()
        good = self.m["get"](p["tasks"], t["id"])
        self.assertEqual((good["notes"], good["status"]), ("Remote", "progress"))
        # The rejected card keeps its edit and is not created twice.
        self.assertEqual(self.m["get"](p["tasks"], bad)["owners"], "nobody")
        created = [q for q, _ in self.calls if "addProjectV2DraftIssue" in q]
        self.assertEqual(len(created), 1)

    def test_unreachable_github_changes_nothing(self):
        t = self.sync()
        self.save(id=t["id"], title="Local")
        self.r["item"]["notes"] = "Remote"
        with patch.object(self.gh, "api", side_effect=OSError("offline")):
            self.m["sync_all"]()
        t = self.read()["tasks"][0]
        self.assertEqual((t["title"], t["notes"]), ("Local", "Old"))
        self.assertIn("offline", self.read()["github"]["error"])

    def test_slow_reads_retry_once_and_writes_never_repeat(self):
        slow = subprocess.TimeoutExpired("gh", 35)
        reply = subprocess.CompletedProcess("gh", 0, '{"data":{"ok":1}}', "")
        for query, replies, calls in [
            ("query{viewer{login}}", [slow, reply], 2),
            ("query{viewer{login}}", [slow, slow], 2),
            ("mutation{x}", [slow, reply], 1),
        ]:
            with (
                self.subTest(query=query, calls=calls),
                patch.object(self.gh.Path, "is_file", return_value=True),
                patch.object(self.gh.subprocess, "run", side_effect=replies) as run,
            ):
                if calls == 2 and reply in replies:
                    self.assertEqual(self.request(query), {"ok": 1})
                else:
                    with self.assertRaises(self.gh.SlowResponse) as caught:
                        self.request(query)
                    self.assertNotIn("Command", str(caught.exception))
                self.assertEqual(run.call_count, calls)

    def test_only_a_second_slow_sync_in_a_row_is_an_error(self):
        t = self.sync()
        self.save(id=t["id"], title="Local")

        def fail(error):
            with patch.object(self.gh, "fetch", side_effect=error):
                self.m["sync_all"]()
            return self.read()["github"]["error"]

        slow = self.gh.SlowResponse("Too long.")
        self.assertEqual(fail(slow), "")
        self.assertEqual(self.read()["tasks"][0]["title"], "Local")
        self.sync()
        self.assertEqual(self.calls[-1][1]["input"]["title"], "Local")
        # The successful sync above starts the count again.
        self.assertEqual(fail(slow), "")
        self.assertEqual(fail(slow), "Too long. Trellis will retry automatically.")
        self.sync()
        # Other failures show at once, and one slow sync does not hide them.
        self.assertEqual(fail(ValueError("No access")), "No access")
        self.assertEqual(fail(slow), "No access")
        self.assertEqual(fail(slow), "Too long. Trellis will retry automatically.")

    def test_archived_cards_stay_linked(self):
        t = self.sync()
        self.assertIn("archivedStates:[ARCHIVED,NOT_ARCHIVED]", self.gh.QUERY_DEPLOY)
        self.r["old"] = copy.deepcopy(self.r["item"])
        self.r["old"]["meta"]["item"] = "old"
        self.r["old"]["archived"] = True
        self.assertEqual(self.m["sync_all"](), [])
        self.assertEqual(len(self.read()["tasks"]), 1)
        # Earlier versions marked an archived card as removed and read-only.
        with self.m["locked"]() as db:
            card = self.m["get"](db["projects"], self.pid)["tasks"][0]
            card["archived"] = card["remote"]["removed"] = True
        self.r["item"]["archived"] = True
        self.assertEqual(self.m["sync_all"](), [])
        t = self.sync()
        self.assertTrue(t["archived"])
        self.assertFalse(t["remote"].get("removed"))
        self.save(id=t["id"], archived=False)
        self.assertFalse(self.sync()["archived"])
        self.assertIn("unarchiveProjectV2Item", self.calls[-1][0])
        self.assertEqual(len(self.calls), 1)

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
