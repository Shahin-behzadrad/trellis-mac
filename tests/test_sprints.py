"""Exercise the real preview store and transport with GitHub replaced by a fixture."""

import contextlib
import datetime as dt
import io
import json
import os
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class Sprints(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(
            os.environ, TRELLIS_DATA=tmp.name, HOME=tmp.name, TRELLIS_PREVIEW="1"
        )
        env.start()
        self.addCleanup(env.stop)
        self.m = runpy.run_path(str(ROOT / "trellis"))
        self.gh = self.m["gh"]
        self.read = self.m["load"]
        self.p = self.ui("read")
        self.pid = self.p["id"]

    def ui(self, op, **args):
        a = dict(op=op, project=getattr(self, "pid", ""), rev=self.read()["rev"])
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.m["ui"]({**a, **args})
        self.p = json.loads(buf.getvalue())["projects"][-1]
        return self.p

    def test_workflow_only_changes_selected_project_and_validates_revision(self):
        before = self.read()
        changed = self.ui("workflow", mode="personal")
        self.assertEqual(changed, {**before["projects"][0], "mode": "personal"})
        for bad in (dict(mode="other"), dict(mode="kanban", rev=before["rev"])):
            with self.assertRaises(ValueError):
                self.ui("workflow", **bad)
        self.assertEqual(self.read()["projects"][0], changed)
        self.ui("workflow", mode="scrum")
        self.assertEqual(self.read()["projects"][0]["tasks"], changed["tasks"])

    def test_sprint_validation_and_concurrent_changes(self):
        self.ui("project", id=self.pid, name="Scrum", mode="scrum")
        first = self.p["sprints"][0]
        self.ui("sprint", action="start", id=first["id"])
        fields = dict(
            action="create", name="Next", start="2027-01-03", end="2027-01-10"
        )
        self.ui("sprint", **fields)
        previous = self.read()
        for bad in (
            fields,
            {**fields, "name": "Other", "end": "2027-01-02"},
            dict(action="start", id=self.p["sprints"][-1]["id"]),
            dict(action="finish", id=first["id"], destination=first["name"]),
            dict(action="finish", id=first["id"], rev=1),
        ):
            with self.assertRaises(ValueError):
                self.ui("sprint", **bad)
            self.assertEqual(self.read(), previous)
        task = next(t for t in self.p["tasks"] if t.get("sample"))
        self.ui("sprint", action="finish", id=first["id"], destination="Next")
        after = next(t for t in self.p["tasks"] if t["id"] == task["id"])
        self.assertEqual(after["sprint"], "Next")
        self.assertEqual(after["review"], task["review"])
        with self.assertRaises(ValueError):
            self.ui(
                "save", task=dict(id=task["id"], version=task["version"], title="Stale")
            )
        with self.assertRaises(ValueError):
            self.ui("save", task=dict(title="Invalid", sprint=first["name"]))
        self.ui("project", id=self.pid, name="Scrum", mode="kanban")
        self.assertEqual(len(self.p["tasks"]), 15)

    def fake(self, q, **variables):
        if q.startswith("mutation"):
            self.writes.append((q, variables))
            self.value = variables.get("value", "")
            return {
                ("update" if self.value else "clear") + "ProjectV2ItemFieldValue": {
                    "projectV2Item": {"id": "item"}
                }
            }
        if "owner:" in q:
            return {"owner": {"projectV2": {"id": "P"}}}
        field = dict(
            name="Sprint",
            id="F",
            configuration=dict(
                completedIterations=[],
                iterations=[
                    dict(
                        id="a",
                        title="Alpha",
                        startDate=str(dt.date.today()),
                        duration=7,
                    ),
                    dict(
                        id="b",
                        title="Beta",
                        startDate=str(dt.date.today() + dt.timedelta(days=7)),
                        duration=7,
                    ),
                ],
            ),
        )
        node = dict(
            id="item",
            isArchived=False,
            updatedAt="1",
            content=dict(
                __typename="Issue",
                id="I",
                title="Example",
                body="",
                createdAt="1",
                updatedAt="1",
                assignees={"nodes": []},
            ),
        )
        node["content"]["__typename"] = "Issue"
        node["iteration"] = dict(iterationId=self.value) if self.value else None
        node["fieldValues"] = dict(
            nodes=[
                dict(
                    iterationId=self.value,
                    field=dict(name="Sprint", id="F"),
                    updatedAt="1",
                )
            ]
            if self.value
            else []
        )
        return dict(
            viewer=dict(login="test"),
            node=dict(
                title="Demo",
                viewerCanUpdate=self.writable,
                public=False,
                url="https://github.com/users/example/projects/1",
                updatedAt="2",
                field=field
                if q == self.gh.ITERATION_QUERY
                else dict(id="status", options=[dict(name="Todo", id="todo")]),
                fields=dict(nodes=[field]),
                items=dict(
                    totalCount=1, nodes=[node], pageInfo=dict(hasNextPage=False)
                ),
            ),
        )

    def connect(self):
        self.value = "a"
        self.writes = []
        self.writable = True
        api = patch.object(self.gh, "api", self.fake)
        api.start()
        self.addCleanup(api.stop)
        self.ui("readBoard", url="https://github.com/users/example/projects/1")
        self.pid = self.p["id"]
        self.tid = self.p["tasks"][0]["id"]
        self.assertEqual(self.p["mode"], "scrum")
        self.assertEqual(self.p["sprints"][0]["state"], "active")
        self.assertEqual(self.p["tasks"][0]["sprint"], "Alpha")

    def move(self, to):
        self.ui(
            "save",
            task=dict(id=self.tid, version=self.p["tasks"][0]["version"], sprint=to),
        )

    def test_pull_and_confirmed_changes(self):
        self.connect()
        self.value = "b"
        self.ui("iterations")
        self.assertEqual(self.p["tasks"][0]["sprint"], "Beta")
        self.move("")
        self.ui("iterations")
        self.assertFalse(self.writes)
        self.ui(
            "iterations", id=self.tid, expected="b", direction="push", confirm="publish"
        )
        self.assertEqual(
            self.writes,
            [(self.gh.CLEAR_ITERATION, dict(project="P", item="item", field="F"))],
        )
        self.move("Alpha")
        self.ui(
            "iterations", id=self.tid, expected="", direction="push", confirm="publish"
        )
        self.assertEqual(
            self.writes[-1],
            (
                self.gh.SET_ITERATION,
                dict(project="P", item="item", field="F", value="a"),
            ),
        )

    def test_conflicts_and_read_only(self):
        self.connect()
        self.move("Beta")
        self.value = ""
        self.ui("iterations")
        self.assertEqual(self.p["tasks"][0]["sprint"], "Beta")
        for expected, confirm, writable in (
            ("a", "publish", True),
            ("", "", True),
            ("", "publish", False),
        ):
            self.writable = writable
            with self.assertRaises(ValueError):
                self.ui(
                    "iterations",
                    id=self.tid,
                    expected=expected,
                    direction="push",
                    confirm=confirm,
                )
        self.assertFalse(self.writes)
        self.ui("iterations", id=self.tid, expected="", direction="pull")
        self.assertEqual(self.p["tasks"][0]["sprint"], "")

    def test_ordinary_mutations_remain_disabled(self):
        with self.assertRaises(ValueError):
            self.gh.api("mutation { other }")


if __name__ == "__main__":
    unittest.main()
