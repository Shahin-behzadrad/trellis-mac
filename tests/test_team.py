import os
import json
from pathlib import Path
import tempfile
import unittest
import subprocess

TOOL = Path(__file__).resolve().parents[1] / "trellis"


class Preview(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = dict(
            os.environ,
            HOME=tmp.name,
            TRELLIS_PREVIEW="1",
            TRELLIS_DATA=str(self.root / "preview"),
        )
        self.board = self.ui("read")["projects"][0]

    def ui(self, op, **args):
        return json.loads(
            subprocess.check_output(
                [TOOL, "ui"],
                input=json.dumps(dict(op=op, **args)),
                text=True,
                env=self.env,
            )
        )

    def test_isolation(self):
        for op in ("link", "sync", "connection", "resolve"):
            self.assertIn("error", self.ui(op))
        source = self.root / "Library/Application Support/Trellis/boards.json"
        source.parent.mkdir(parents=True)
        self.board["tasks"][0].update(
            privateNote="local",
            handoff="private",
            remote={"number": 22},
            attachments=["file"],
        )
        self.board["github"] = {"id": "project"}
        data = json.dumps(dict(projects=[self.board]))
        source.write_text(data)
        copy = self.ui("snapshot", source=self.board["id"])["projects"][-1]
        self.assertNotIn("github", copy)
        self.assertNotEqual(copy["id"], self.board["id"])
        self.assertFalse(
            {"privateNote", "handoff", "remote", "attachments"} & set(copy["tasks"][0])
        )
        self.assertEqual(source.read_text(), data)

    def test_build_signoff(self):
        card = next(t for t in self.board["tasks"] if t.get("sample"))

        def save(**fields):
            return self.ui(
                "save",
                project=self.board["id"],
                task=dict(id=card["id"], version=card["version"], **fields),
            )

        self.assertIn("error", save(decision="accepted"))
        self.assertIn("error", save(status="done"))
        self.assertIn("error", save(decision="changes", feedback=""))
        save(checked=card["criteria"].splitlines())
        self.assertIn("error", save(decision="accepted"))
        card["version"] += 1
        save(decision="accepted")
        card["version"] += 1
        updated = save(preview="https://example.com")["projects"][0]["tasks"]
        t = next(t for t in updated if t["id"] == card["id"])
        self.assertEqual((t["review"], t["checked"]), ("draft", []))

    def test_cycle_and_import_scope(self):
        plan = dict(
            name="Team",
            format="trellis-plan-1",
            items=[
                dict(
                    id="a",
                    title="First",
                    requires=["b"],
                    privateNote="no",
                    attach=["secret"],
                ),
                dict(id="b", title="Other", requires=["a"]),
            ],
        )
        self.assertIn("error", self.ui("importPlan", plan=plan))
        plan["items"][1]["requires"] = []
        data = self.ui("importPlan", plan=plan)
        p = data["projects"][-1]
        self.assertEqual(len(data["projects"]), 2)
        self.assertNotIn("privateNote", p["tasks"][0])
        self.assertEqual(p["tasks"][0]["requires"], [p["tasks"][1]["id"]])
        self.assertEqual(
            self.ui("recover", project=self.board["id"], backup="previous.json")[
                "projects"
            ][-1]["tasks"][0]["title"],
            self.board["tasks"][0]["title"],
        )


if __name__ == "__main__":
    unittest.main()
